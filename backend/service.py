from pathlib import Path
import json
import re
import os
import shutil
import threading
from datetime import datetime
from uuid import uuid4
from video_processor import probe,convert_to_video_note,ConversionCancelled,tool
from bot_runtime import Runtime

DEFAULT={'duration':60,'size':640,'crf':20,'allowed_ids':[]}

def validate(value):
    if not isinstance(value,dict) or set(value)-set(DEFAULT):raise ValueError('Неизвестные настройки.')
    result={**DEFAULT,**value}
    if type(result['duration']) is not int or not 1<=result['duration']<=60:raise ValueError('Длительность должна быть от 1 до 60 секунд.')
    if result['size'] not in {320,480,640} or type(result['size']) is not int:raise ValueError('Размер: 320, 480 или 640.')
    if type(result['crf']) is not int or not 16<=result['crf']<=30:raise ValueError('Качество CRF: 16–30.')
    if not isinstance(result['allowed_ids'],list) or len(result['allowed_ids'])>100 or any(type(v) is not int or v<=0 for v in result['allowed_ids']):raise ValueError('Укажите числовые Telegram ID, до 100 пользователей.')
    return result

class Service:
    def __init__(self,profile,emit=lambda value:None):
        self.profile=Path(profile);self.profile.mkdir(parents=True,exist_ok=True)
        self.preview_dir=self.profile/'preview';self.preview_dir.mkdir(exist_ok=True)
        for cached in self.preview_dir.glob('*.mp4'):
            if cached.is_file() and re.fullmatch(r'(?:encode-)?[0-9a-f]{32}\.mp4',cached.name):
                try:cached.unlink()
                except OSError:pass
        self.emit=emit;self.lock=threading.RLock();self.thread=None;self.cancel=threading.Event();self.source=None;self.history=[];self.settings=dict(DEFAULT);self.error=None
        self.local={'status':'idle','progress':0,'result':None};self.bot={'status':'stopped','username':None,'queued':0,'completed':0,'failed':0,'stage':'idle','error':None}
        for name in ('settings','history'):
            path=self.profile/(name+'.json')
            if path.exists():
                try:
                    data=json.loads(path.read_text(encoding='utf-8'))
                    if name=='settings':self.settings=validate(data)
                    elif isinstance(data,list):self.history=data[-50:]
                    else:raise ValueError('Неверная история.')
                except (ValueError,OSError):self.error='Не удалось прочитать '+name+'.json. Исходный файл сохранён; исправьте его и перезапустите приложение.'
        self.runtime=Runtime(self.bot_event)

    def bot_event(self,**values):
        with self.lock:
            for name in ('completed','failed'):
                if name in values:values[name]=self.bot[name]+values[name]
            self.bot.update(values);self.notify()

    def save(self,name,value):
        path=self.profile/(name+'.json');tmp=path.with_suffix('.tmp')
        tmp.write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding='utf-8');os.replace(tmp,path)

    def snapshot(self):
        with self.lock:return json.loads(json.dumps({'settings':self.settings,'source':self.source,'local':self.local,'bot':self.bot,'history':self.history,'error':self.error},ensure_ascii=False))

    def notify(self):self.emit(self.snapshot())
    def busy(self):return self.thread and self.thread.is_alive()
    def bot_busy(self):return self.runtime.thread and self.runtime.thread.is_alive()

    def dispatch(self,method,params=None):
        params=params or {}
        if method in {'bootstrap','snapshot'}:return self.snapshot()
        if method=='cancel':self.cancel.set();return self.snapshot()
        if method=='stop_bot':self.runtime.stop();return self.snapshot()
        if method=='shutdown':
            if self.busy() or self.bot_busy():raise ValueError('Сначала остановите обработку и бота.')
            return True
        if method=='preview':return self.local.get('result',{}).get('path') if self.local.get('result') else None
        if self.error and method in {'configure','convert'}:raise ValueError(self.error)
        if method=='configure':
            if self.busy() or self.bot_busy():raise ValueError('Сначала остановите текущую работу.')
            settings=validate({**self.settings,**params});self.save('settings',settings);self.settings=settings;return self.snapshot()
        if method=='select':
            if self.busy():raise ValueError('Обработка уже выполняется.')
            path=Path(params['path']).absolute()
            if not path.is_file() or path.suffix.lower() not in {'.mp4','.mov','.mkv','.webm','.gif'}:raise ValueError('Выберите MP4, MOV, MKV, WEBM или GIF.')
            if path.stat().st_size>2*1024**3:raise ValueError('Локальный файл больше 2 ГБ.')
            info=probe(path);self.source={'path':str(path),'name':path.name,**info};return self.snapshot()
        if method=='convert':
            if self.busy():raise ValueError('Обработка уже выполняется.')
            if not self.source:raise ValueError('Сначала выберите видео.')
            source=dict(self.source);settings=dict(self.settings);self.cancel.clear();old=self.local.get('result')
            self.local={'status':'running','progress':0,'result':old}
            def progress(value):
                with self.lock:self.local['progress']=value;self.notify()
            def run():
                target=self.preview_dir/(uuid4().hex+'.mp4')
                try:
                    convert_to_video_note(Path(source['path']),target,max_duration=settings['duration'],size=settings['size'],crf=settings['crf'],cancel=self.cancel,progress=progress)
                    info=probe(target)
                    result={'path':str(target),'id':target.stem,'name':source['name'],**info}
                    with self.lock:
                        self.local.update(status='done',result=result)
                        self.history.append({'name':source['name'],'time':datetime.now().isoformat(timespec='seconds'),'duration':info['duration'],'bytes':info['bytes']});self.history=self.history[-50:]
                        try:self.save('history',self.history)
                        except OSError:self.local['warning']='Видео готово, но журнал не удалось сохранить.'
                    if old:
                        try:Path(old['path']).unlink(missing_ok=True)
                        except OSError:pass
                except ConversionCancelled:
                    with self.lock:self.local.update(status='cancelled',result=old)
                except Exception:
                    target.unlink(missing_ok=True)
                    with self.lock:self.local.update(status='error',error='Не удалось обработать видео. Проверьте файл и доступное место.',result=old)
                finally:self.notify()
            self.thread=threading.Thread(target=run,name='local-conversion');self.thread.start();return self.snapshot()
        if method=='export':
            result=self.local.get('result')
            if not result:raise ValueError('Сначала создайте кружок.')
            target=Path(params['path'])
            if target.suffix.lower()!='.mp4' or target.exists():raise ValueError('Выберите новое имя MP4. Существующие файлы не перезаписываются.')
            created=False
            try:
                with target.open('xb') as dst,Path(result['path']).open('rb') as src:
                    created=True;shutil.copyfileobj(src,dst)
            except Exception:
                if created:target.unlink(missing_ok=True)
                raise
            return True
        if method=='start_bot':
            if self.error:raise ValueError(self.error)
            self.runtime.start(params['token'],dict(self.settings));return self.snapshot()
        raise ValueError('Неизвестная команда.')
