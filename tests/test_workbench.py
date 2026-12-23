"""Integration and security regression tests (no internet, no corporate data)."""
import io
import json
import os
import shutil
import stat
import tempfile
import threading
import time
import unittest
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from fastapi.testclient import TestClient

from backend.app import checks, config, projects
from backend.app.main import app

HEADERS={"X-QA-Client":"workspace"}

def zipped(entries):
    buffer=io.BytesIO()
    with zipfile.ZipFile(buffer,"w",zipfile.ZIP_DEFLATED) as z:
        for name,data in entries.items(): z.writestr(name,data)
    return buffer.getvalue()

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(404 if self.path=="/missing" else 200)
        self.send_header("Content-Type","application/json")
        self.send_header("X-Content-Type-Options","nosniff")
        self.end_headers()
        self.wfile.write(b'{"status":"ok","data":{"id":1}}')
    def log_message(self,*args): pass

class WorkbenchTests(unittest.TestCase):
    def setUp(self):
        self.client=TestClient(app,base_url="http://127.0.0.1:8765",client=("127.0.0.1",12345),headers=HEADERS)
        self.client.__enter__()
    def tearDown(self):
        self.client.__exit__(None,None,None)
    def post(self,path,payload=None):
        return self.client.post(path,json=payload or {})
    def demo(self):
        result=self.post("/api/projects/demo")
        self.assertEqual(result.status_code,201,result.text)
        return result.json()
    def catalog(self,p): return self.client.get(f"/api/projects/{p['id']}/catalog").json()
    def run_tests(self,p,ids,**kw):
        response=self.post("/api/runs",{"project_id":p["id"],"task_ids":ids,**kw})
        self.assertEqual(response.status_code,201,response.text)
        return response.json()["id"]
    def wait_run(self,rid,timeout=15):
        start=time.monotonic()
        while time.monotonic()-start<timeout:
            r=self.client.get("/api/runs/"+rid).json()
            if r["state"] not in {"queued","running"}:return r
            time.sleep(.05)
        self.fail("Run did not terminate.")
    def custom(self,p,**args):
        r=self.post(f"/api/projects/{p['id']}/automations",args)
        self.assertEqual(r.status_code,201,r.text)
        return r.json()["id"]
    def test_loopback_boundary_origin_csrf_cache(self):
        self.assertEqual(self.client.get("/api/session",headers={"Host":"evil.example"}).status_code,403)
        self.assertEqual(self.client.get("/api/session",headers={"Origin":"https://evil.example"}).status_code,403)
        self.assertEqual(self.client.post("/api/projects/demo",headers={"X-QA-Client":"wrong"},json={}).status_code,403)
        r=self.client.get("/")
        self.assertEqual(r.status_code,200)
        self.assertEqual(r.headers["cache-control"],"no-store")
        self.assertIn("frame-ancestors 'none'",r.headers["content-security-policy"])
        self.assertFalse(self.client.get("/api/session").json()["telemetry"])
    def test_demo_and_pdf_real_results(self):
        p=self.demo(); ids=[x["id"] for x in self.catalog(p) if x["selected"]]
        rid=self.run_tests(p,ids); run=self.wait_run(rid)
        self.assertEqual(run["state"],"completed")
        results={x["kind"]:x for x in run["results"]}
        self.assertEqual(results["json"]["state"],"failed")
        self.assertEqual(results["json"]["details"][0]["file"],"settings.json")
        self.assertEqual(results["html"]["state"],"failed")
        self.assertEqual(results["python"]["state"],"passed")
        self.assertEqual(results["lockfile"]["state"],"skipped")
        self.assertEqual(results["inventory"]["state"],"passed")
        pdf=self.client.get(f"/api/runs/{rid}/report.pdf")
        self.assertEqual(pdf.status_code,200)
        self.assertTrue(pdf.content.startswith(b"%PDF"))
        report=self.client.get(f"/api/runs/{rid}/report.json")
        self.assertEqual(report.status_code,200)
        self.assertNotIn("plan",report.json())
        self.assertEqual(report.json()["counts"]["failed"],2)
    def test_zip_import_excludes_private_files_and_detects_stack(self):
        payload=zipped({"project/package.json":'{"scripts":{"test":"node test.js"},"devDependencies":{"vitest":"1"}}',"project/README.md":"hi","project/.env":"DO_NOT_RETAIN","project/id_rsa":"DO_NOT_RETAIN","project/node_modules/a.js":"ignored"})
        r=self.client.post("/api/projects/import-zip",files={"file":("sample.zip",payload,"application/zip")})
        self.assertEqual(r.status_code,201,r.text)
        p=r.json();root=Path(p["root"])
        self.assertFalse((root/".env").exists());self.assertFalse((root/"id_rsa").exists());self.assertFalse((root/"node_modules").exists())
        self.assertIn("Vitest",p["stack"])
        self.assertIn("script-test",[x["id"] for x in self.catalog(p)])
        self.assertEqual(list(config.DATA.glob("*.zip")),[])
    def test_zip_traversal_and_symlink_rejected(self):
        for filename in ("../escape.txt","/root.txt","C:/secret.txt","project/CON.txt"):
            r=self.client.post("/api/projects/import-zip",files={"file":("bad.zip",zipped({filename:"no"}),"application/zip")})
            self.assertEqual(r.status_code,400,r.text)
        b=io.BytesIO()
        with zipfile.ZipFile(b,"w") as z:
            info=zipfile.ZipInfo("link");info.create_system=3;info.external_attr=(stat.S_IFLNK|0o777)<<16
            z.writestr(info,"/etc/passwd")
        self.assertEqual(self.client.post("/api/projects/import-zip",files={"file":("bad.zip",b.getvalue(),"application/zip")}).status_code,400)
        self.assertEqual(len(list(config.PROJECTS.iterdir())),0)
    def test_zip_case_collision(self):
        r=self.client.post("/api/projects/import-zip",files={"file":("bad.zip",zipped({"a.JSON":"{}","A.json":"{}"}),"application/zip")})
        self.assertEqual(r.status_code,400)
    def test_folder_import(self):
        r=self.client.post("/api/projects/import-folder",files=[("files",("repo/README.md",b"hello")),("files",("repo/main.py",b"print('ok')")),("files",("repo/.env",b"SECRET"))],data={"name":"Folder"})
        self.assertEqual(r.status_code,201,r.text)
        self.assertEqual(r.json()["name"],"Folder")
        self.assertFalse((Path(r.json()["root"])/".env").exists())
    def test_command_opt_in_failure_and_no_capture(self):
        p=self.demo()
        aid=self.custom(p,name="Exit 7",kind="command",executable="python",args=["-c","print('diagnostic'); raise SystemExit(7)"],timeout=10)
        denied=self.post("/api/runs",{"project_id":p["id"],"task_ids":[aid]})
        self.assertEqual(denied.status_code,400)
        r=self.wait_run(self.run_tests(p,[aid],allow_commands=True))
        self.assertEqual(r["results"][0]["state"],"failed")
        self.assertEqual(r["results"][0]["log"],"")
        self.assertIn("7",r["results"][0]["summary"])
        r=self.wait_run(self.run_tests(p,[aid],allow_commands=True,retain_output=True))
        self.assertIn("diagnostic",r["results"][0]["log"])
    @unittest.skipUnless(shutil.which("npm") and shutil.which("node"),"Node/npm not installed")
    def test_detected_node_script_from_imported_zip(self):
        data=zipped({"node-project/package.json":'{"name":"local-qa-fixture","version":"1.0.0","scripts":{"test":"node test.cjs"}}',
                     "node-project/test.cjs":"const assert = require('node:assert/strict'); assert.equal(2+2,4);",
                     "node-project/README.md":"Fixture de pruebas local"})
        response=self.client.post("/api/projects/import-zip",files={"file":("node-project.zip",data,"application/zip")})
        self.assertEqual(response.status_code,201,response.text)
        p=response.json()
        rid=self.run_tests(p,["script-test"],allow_commands=True,retain_output=True)
        result=self.wait_run(rid)["results"][0]
        self.assertEqual(result["state"],"passed",result)
    def test_timeout_is_error(self):
        p=self.demo();aid=self.custom(p,name="Timeout",kind="command",executable="python",args=["-c","import time; time.sleep(15)"],timeout=1)
        r=self.wait_run(self.run_tests(p,[aid],allow_commands=True))
        self.assertEqual(r["results"][0]["state"],"error")
        self.assertIn("tiempo",r["results"][0]["summary"])
    def test_secret_indicators_omit_raw_value(self):
        p=self.demo();root=Path(p["root"])
        secret="ghp_"+("A"*36)
        (root/"config.js").write_text("const value = '"+secret+"';")
        result=self.wait_run(self.run_tests(p,["builtin-secrets"]))["results"][0]
        self.assertEqual(result["state"],"failed")
        self.assertNotIn(secret,json.dumps(result))
        self.assertEqual(result["details"][0]["file"],"config.js")
    def test_missing_tool_is_skipped_not_passed(self):
        p=self.demo();aid=self.custom(p,name="Missing",kind="command",executable="qa-not-installed-83f6",args=[])
        r=self.wait_run(self.run_tests(p,[aid],allow_commands=True))
        self.assertEqual(r["results"][0]["state"],"skipped")
    def test_invalid_command_and_cwd_and_credential(self):
        p=self.demo()
        for args in [{"executable":"python && bash"},{"executable":"python","cwd":"../outside"},{"executable":"python","args":["--password","bad"]}]:
            r=self.post(f"/api/projects/{p['id']}/automations",{"name":"invalid","kind":"command",**args})
            self.assertEqual(r.status_code,400,r.text)
    def test_cancel_running(self):
        p=self.demo();aid=self.custom(p,name="sleep",kind="command",executable="python",args=["-c","import time; time.sleep(30)"],timeout=40)
        rid=self.run_tests(p,[aid],allow_commands=True)
        time.sleep(.25)
        self.assertEqual(self.post(f"/api/runs/{rid}/cancel").status_code,200)
        r=self.wait_run(rid)
        self.assertEqual(r["state"],"cancelled");self.assertEqual(r["results"][0]["state"],"cancelled")
    def test_http_authorization_contract_headers_status(self):
        server=ThreadingHTTPServer(("127.0.0.1",0),Handler)
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        try:
            p=self.demo();base=f"http://127.0.0.1:{server.server_port}"
            result=self.client.patch(f"/api/projects/{p['id']}",json={"name":p["name"],"base_url":base})
            self.assertEqual(result.status_code,200,result.text)
            ids=[self.custom(p,name="JSON ok",kind="json_api",keys=["data.id"]),self.custom(p,name="Header missing",kind="headers",headers=["Content-Security-Policy"]),self.custom(p,name="Missing",kind="http",path="/missing"),self.custom(p,name="Latency",kind="latency",threshold_ms=10000,samples=2)]
            self.assertEqual(self.post("/api/runs",{"project_id":p["id"],"task_ids":ids}).status_code,400)
            run=self.wait_run(self.run_tests(p,ids,allow_http=True))
            self.assertEqual([r["state"] for r in run["results"]],["passed","failed","failed","passed"])
            self.assertNotIn('"data"',json.dumps(run["results"]))
        finally:
            server.shutdown();server.server_close()
    def test_update_delete_automation_and_clear(self):
        p=self.demo();aid=self.custom(p,name="HTTP",kind="http")
        path=f"/api/projects/{p['id']}/automations/{aid}"
        self.assertEqual(self.client.put(path,json={"name":"Renamed","kind":"http","expected":204}).status_code,200)
        self.assertEqual(next(t for t in self.catalog(p) if t["id"]==aid)["name"],"Renamed")
        self.assertEqual(self.client.delete(path).status_code,204)
        orig=Path(p["root"]);self.assertTrue(orig.exists())
        self.assertEqual(self.client.delete("/api/session").status_code,204)
        self.assertFalse(orig.exists());self.assertEqual(self.client.get("/api/projects").json(),[])
        self.assertEqual(self.client.get("/api/runs").json(),[])
    def test_local_folder_not_deleted(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);(root/"keep.py").write_text("x=1")
            r=self.post("/api/projects/local",{"path":str(root)})
            self.assertEqual(r.status_code,201,r.text)
            self.assertEqual(self.client.delete("/api/projects/"+r.json()["id"]).status_code,204)
            self.assertTrue((root/"keep.py").exists())
    def test_session_is_ephemeral(self):
        p=self.demo();root=Path(p["root"]);private_dir=config.DATA
        self.assertTrue(root.exists())
        self.assertFalse(any(private_dir.glob("*.sqlite*")))
        # Actual lifespan exit destroys both the temporary directory and in-memory DB.
        self.client.__exit__(None,None,None)
        self.assertFalse(private_dir.exists())
        self.client.__enter__()
        self.assertEqual(self.client.get("/api/projects").json(),[])
    def test_sensitive_output_redacted(self):
        value=checks.sanitize_log("password = 'very-sensitive-value'\nAuthorization: Bearer abcdefghijk\nOK")
        self.assertNotIn("very-sensitive-value",value)
        self.assertNotIn("abcdefghijk",value)
        self.assertIn("OK",value)
    def test_url_rejects_credentials_and_cross_origin_path(self):
        for url in ("https://user:pass@example.com","file:///etc/passwd","http://example.com?token=secret"):
            with self.assertRaises(ValueError): checks.validate_base(url)
        for path in ("//example.com","/x?token=y","/x#fragment","http://example.com"):
            with self.assertRaises(ValueError): checks.target_url("http://localhost:8000",path)

if __name__=="__main__":
    unittest.main()
