import asyncio,threading,time
from types import SimpleNamespace
import pytest
from bot_runtime import Runtime

def test_polling_start_stop_queue_and_access_without_telegram(monkeypatch):
    import aiogram
    events=[];sent=[];ready=threading.Event()
    class FakeBot:
        def __init__(self,token,session):self.session=session
        async def get_me(self):return SimpleNamespace(username='synthetic_bot')
        async def get_webhook_info(self):return SimpleNamespace(url='')
    class Message:
        def __init__(self,user):
            self.from_user=SimpleNamespace(id=user);self.video=SimpleNamespace(file_id='own',file_name='own.mp4',file_size=100);self.document=None;self.animation=None
        async def answer(self,text):
            sent.append(text)
            async def edit(value):sent.append(value)
            return SimpleNamespace(edit_text=edit)
    class FakeDispatcher:
        def include_router(self,router):self.router=router
        async def start_polling(self,*args,**kwargs):
            callback=self.router.message.handlers[1].callback
            await callback(Message(999))
            assert not sent
            await asyncio.gather(*(callback(Message(123)) for _ in range(20)))
            ready.set()
            while True:await asyncio.sleep(.05)
    monkeypatch.setattr(aiogram,'Bot',FakeBot);monkeypatch.setattr(aiogram,'Dispatcher',FakeDispatcher)
    runtime=Runtime(lambda **event:events.append(event))
    async def process(*args):await asyncio.sleep(5)
    monkeypatch.setattr(runtime,'process',process)
    runtime.start('SYNTHETIC NEVER USED',{'duration':15,'size':320,'crf':20,'allowed_ids':[123]})
    try:
        assert ready.wait(5)
        assert any(event.get('status')=='running' for event in events)
        assert max(event.get('queued',0) for event in events)<=10
        assert any('заполнена' in message for message in sent)
    finally:runtime.stop();runtime.thread.join(5)
    assert not runtime.thread.is_alive()
    assert events[-1]['status']=='stopped'

def test_stop_during_connection_closes_session(monkeypatch):
    import aiogram
    ready=threading.Event();closed=threading.Event();events=[]
    class FakeBot:
        def __init__(self,token,session):
            self.session=session
            original=session.close
            async def close():closed.set();await original()
            session.close=close
        async def get_me(self):ready.set();await asyncio.sleep(30)
    monkeypatch.setattr(aiogram,'Bot',FakeBot)
    runtime=Runtime(lambda **event:events.append(event));runtime.start('SYNTHETIC',{'allowed_ids':[]})
    try:assert ready.wait(5)
    finally:runtime.stop();runtime.thread.join(5)
    assert not runtime.thread.is_alive() and closed.is_set()
    assert not any(event.get('status')=='error' for event in events)

def test_stopping_idle_bot_does_not_leave_stopping_status():
    events=[];runtime=Runtime(lambda **event:events.append(event));runtime.stop()
    assert events[-1]['status']=='stopped'
