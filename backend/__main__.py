import argparse
import uvicorn

def main():
    parser=argparse.ArgumentParser(description="QA Workbench · local")
    parser.add_argument("--port",type=int,default=8765)
    args=parser.parse_args()
    # Intentionally no external bind or HTTP access logging.
    uvicorn.run("backend.app.main:app",host="127.0.0.1",port=args.port,
                access_log=False,proxy_headers=False,server_header=False,log_level="warning")
if __name__=="__main__":
    main()
