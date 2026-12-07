from pathlib import Path
import argparse,json,sys,threading,logging
if not getattr(sys,'frozen',False):sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from backend.service import Service

def main():
    logging.disable(logging.CRITICAL)
    parser=argparse.ArgumentParser();parser.add_argument('--profile-dir',required=True);args=parser.parse_args()
    for stream in (sys.stdout,sys.stdin,sys.stderr):
        if hasattr(stream,'reconfigure'):stream.reconfigure(encoding='utf-8')
    lock=threading.Lock()
    def send(value):
        with lock:print(json.dumps(value,ensure_ascii=False),flush=True)
    service=Service(args.profile_dir,lambda value:send({'event':'snapshot','payload':value}))
    for line in sys.stdin:
        request={}
        try:
            request=json.loads(line);result=service.dispatch(request['method'],request.get('params'));send({'id':request['id'],'result':result})
            if request['method']=='shutdown':break
        except Exception as exc:
            message=str(exc) if request.get('method')!='start_bot' else 'Не удалось запустить бота. Проверьте токен и настройки.'
            send({'id':request.get('id'),'error':message})
    service.cancel.set()
    if service.bot_busy():service.runtime.stop();service.runtime.thread.join()
    if service.thread:service.thread.join()
if __name__=='__main__':
    import multiprocessing
    multiprocessing.freeze_support();main()
