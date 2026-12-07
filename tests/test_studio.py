from pathlib import Path
import asyncio,json,threading,shutil,time
from types import SimpleNamespace
import pytest
from video_processor import probe,convert_to_video_note,ConversionCancelled,VideoProcessingError
from backend.service import Service,validate
from bot_runtime import Runtime,media,MAX_DOWNLOAD

def test_real_audio_geometry_duration_and_progress(clip,tmp_path):
    output=tmp_path/'note.mp4';progress=[]
    convert_to_video_note(clip,output,max_duration=1,size=320,progress=progress.append)
    info=probe(output)
    assert info['width']==info['height']==320 and info['audio'] and .9<=info['duration']<=1.15
    assert progress[-1]==100 and all(0<=n<=100 for n in progress)

def test_original_and_existing_output_are_never_overwritten(clip,tmp_path):
    original=clip.read_bytes();target=tmp_path/'existing.mp4';target.write_bytes(b'KEEP')
    with pytest.raises(VideoProcessingError):convert_to_video_note(clip,target)
    assert target.read_bytes()==b'KEEP' and clip.read_bytes()==original
    with pytest.raises(VideoProcessingError):convert_to_video_note(clip,clip)

def test_real_cancellation_removes_partial_output(clip,tmp_path):
    flag=threading.Event();flag.set();target=tmp_path/'cancel.mp4'
    with pytest.raises(ConversionCancelled):convert_to_video_note(clip,target,cancel=flag)
    assert not target.exists() and not list(tmp_path.glob('encode-*'))

def test_corrupt_video_fails_cleanly(tmp_path):
    file=tmp_path/'bad.mp4';file.write_bytes(b'BAD')
    with pytest.raises(VideoProcessingError):probe(file)

@pytest.mark.parametrize('patch',[{'duration':0},{'duration':61},{'size':128},{'crf':99},{'allowed_ids':['name']},{'allowed_ids':[-1]},{'unknown':True}])
def test_invalid_settings(patch):
    with pytest.raises(ValueError):validate(patch)

def wait(service):
    service.thread.join(15);assert not service.busy();return service.snapshot()

def test_local_service_export_and_persistence(clip,tmp_path):
    service=Service(tmp_path/'profile')
    service.dispatch('configure',{'size':320,'duration':1,'allowed_ids':[123]})
    service.dispatch('select',{'path':str(clip)})
    service.dispatch('convert');state=wait(service)
    assert state['local']['status']=='done'
    target=tmp_path/'export.mp4';service.dispatch('export',{'path':str(target)})
    assert target.is_file()
    with pytest.raises(ValueError):service.dispatch('export',{'path':str(target)})
    again=Service(tmp_path/'profile')
    assert again.settings['allowed_ids']==[123] and len(again.history)==1

def test_corrupt_settings_preserved(tmp_path):
    (tmp_path/'settings.json').write_text('BROKEN')
    service=Service(tmp_path)
    with pytest.raises(ValueError):service.dispatch('configure',{'size':320})
    assert (tmp_path/'settings.json').read_text()=='BROKEN'

def test_module_import_does_not_require_or_read_token(monkeypatch):
    import config,importlib
    monkeypatch.delenv('BOT_TOKEN',raising=False)
    importlib.reload(config)
    assert not hasattr(config,'BOT_TOKEN')

@pytest.mark.parametrize('suffix,valid',[('.mp4',True),('.MOV',True),('.mkv',True),('.webm',True),('.gif',True),('.txt',False),('.exe',False)])
def test_document_type_selection(suffix,valid):
    message=SimpleNamespace(video=None,animation=None,document=SimpleNamespace(file_name='own'+suffix))
    assert bool(media(message))==valid

def test_runtime_sends_own_processed_video_and_status_delete_failure_is_not_failure(clip,tmp_path):
    events=[];sent=[]
    class Status:
        async def edit_text(self,text):pass
        async def delete(self):raise RuntimeError('synthetic deletion failure')
    class Bot:
        async def get_file(self,file_id):return SimpleNamespace(file_path='synthetic',file_size=clip.stat().st_size)
        async def download_file(self,file_path,destination,timeout):shutil.copy2(clip,destination)
    class Message:
        video=SimpleNamespace(file_id='own',file_name='own.mp4');animation=None;document=None
        async def answer_video_note(self,**kwargs):
            path=Path(kwargs['video_note'].path);assert path.exists();sent.append(probe(path))
    runtime=Runtime(lambda **event:events.append(event))
    asyncio.run(runtime.process(Message(),Bot(),{'duration':1,'size':320,'crf':20},Status()))
    assert len(sent)==1 and any(event.get('completed')==1 for event in events)
    assert not any(event.get('failed') for event in events)

def test_runtime_rejects_oversized_download_without_conversion():
    events=[]
    class Bot:
        async def get_file(self,file_id):return SimpleNamespace(file_path='synthetic',file_size=MAX_DOWNLOAD+1)
        async def download_file(self,*args,**kwargs):pytest.fail('Should not download')
    class Status:
        async def edit_text(self,text):pass
    message=SimpleNamespace(video=SimpleNamespace(file_id='own',file_name='own.mp4'),animation=None,document=None)
    asyncio.run(Runtime(lambda **e:events.append(e)).process(message,Bot(),{'duration':60,'size':640,'crf':20},Status()))
    assert any(event.get('failed')==1 for event in events)

def test_runtime_stop_before_download_is_safe():
    runtime=Runtime();runtime.stop();assert runtime.stop_event.is_set() and runtime.convert_cancel.is_set()
