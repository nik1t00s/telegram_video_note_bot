from __future__ import annotations
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import threading
import time
from uuid import uuid4

class VideoProcessingError(RuntimeError):pass
class ConversionCancelled(VideoProcessingError):pass

TOOLS=Path(os.environ.get('VIDEO_NOTE_TOOLS','')) if os.environ.get('VIDEO_NOTE_TOOLS') else None

def tool(name):
    candidate=TOOLS/(name+'.exe') if TOOLS else None
    value=str(candidate) if candidate and candidate.is_file() else shutil.which(name)
    if not value:raise VideoProcessingError('Не найден '+name+'. Используйте полную папку готовой сборки.')
    return value

def _ensure_tool_available(name):tool(name)

def _run_command(command):
    try:return subprocess.run(command,check=True,capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=30,creationflags=0x08000000 if os.name=='nt' else 0)
    except (OSError,subprocess.SubprocessError) as exc:raise VideoProcessingError('Не удалось прочитать видео. Проверьте формат и целостность файла.') from exc

def probe(path):
    command=[tool('ffprobe'),'-v','error','-protocol_whitelist','file,pipe','-format_whitelist','mov,matroska,webm,gif','-show_streams','-show_format','-of','json',str(Path(path).absolute())]
    try:
        data=json.loads(_run_command(command).stdout)
        videos=[s for s in data.get('streams',[]) if s.get('codec_type')=='video' and not s.get('disposition',{}).get('attached_pic')]
        if not videos:raise ValueError()
        video=videos[0];duration=float(data.get('format',{}).get('duration',video.get('duration',0)))
        width=int(video['width']);height=int(video['height'])
        if not math.isfinite(duration) or duration<=0 or width<=0 or height<=0 or width*height>4096*4096:raise ValueError()
        return {'duration':duration,'width':width,'height':height,'audio':any(s.get('codec_type')=='audio' for s in data.get('streams',[])),'codec':video.get('codec_name'),'bytes':Path(path).stat().st_size}
    except (ValueError,TypeError,KeyError) as exc:raise VideoProcessingError('Видео не содержит корректного видеопотока или превышает разрешение 4096×4096.') from exc

def get_video_duration(path):
    # Kept independently for callers and legacy regression tests.
    _ensure_tool_available('ffprobe')
    try:
        data=json.loads(_run_command([tool('ffprobe'),'-v','error','-show_entries','format=duration','-of','json',str(path)]).stdout)
        value=float(data['format']['duration'])
        if not math.isfinite(value) or value<=0:raise ValueError()
        return value
    except (KeyError,TypeError,ValueError) as exc:raise VideoProcessingError('Некорректная длительность видео.') from exc

def has_audio_stream(path):return probe(path)['audio']

def convert_to_video_note(input_path,output_path,max_duration=60,size=640,crf=20,*,cancel=None,progress=lambda value:None):
    if type(size) is not int or size<64 or size>640 or size%2 or not 1<=max_duration<=60 or not 0<=crf<=51:raise VideoProcessingError('Допустимы 1–60 секунд, чётный размер 64–640 и CRF 0–51.')
    source=Path(input_path).absolute();target=Path(output_path).absolute()
    if source==target or target.exists():raise VideoProcessingError('Итоговый файл уже существует. Выберите новое имя.')
    target.parent.mkdir(parents=True,exist_ok=True)
    info=probe(source);duration=min(info['duration'],max_duration)
    temporary=target.with_name('encode-'+uuid4().hex+'.mp4')
    args=[tool('ffmpeg'),'-hide_banner','-loglevel','error','-nostdin','-n','-protocol_whitelist','file,pipe','-format_whitelist','mov,matroska,webm,gif','-i',str(source),'-t',str(duration),'-map','0:v:0','-vf',f"crop='min(iw,ih)':'min(iw,ih)',scale={size}:{size}:flags=lanczos,setsar=1,fps=30",'-c:v','libx264','-preset','medium','-crf',str(crf),'-pix_fmt','yuv420p']
    args+=['-map','0:a:0?','-c:a','aac','-b:a','96k'] if info['audio'] else ['-an']
    args+=['-map_metadata','-1','-movflags','+faststart','-progress','pipe:1','-nostats',str(temporary)]
    proc=None;stop=cancel or threading.Event()
    try:
        proc=subprocess.Popen(args,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True,encoding='utf-8',creationflags=0x08000000 if os.name=='nt' else 0)
        def watch():
            started=time.monotonic()
            while proc.poll() is None:
                if stop.is_set() or time.monotonic()-started>600:
                    proc.terminate();return
                time.sleep(.05)
        threading.Thread(target=watch,daemon=True).start()
        for line in proc.stdout:
            if line.startswith('out_time_us='):
                try:progress(min(99,int(float(line.split('=')[1])/1000000/duration*100)))
                except ValueError:pass
        code=proc.wait()
        if stop.is_set():raise ConversionCancelled('Обработка остановлена.')
        if code or not temporary.is_file() or temporary.stat().st_size==0:raise VideoProcessingError('FFmpeg не смог обработать видео или превышено время 10 минут.')
        verified=probe(temporary)
        if verified['width']!=size or verified['height']!=size or verified['duration']>max_duration+.15:raise VideoProcessingError('Готовое видео не прошло проверку.')
        if target.exists():raise VideoProcessingError('Имя результата уже занято.')
        # Exclusive destination: never replace a user file created while encoding.
        created=False
        try:
            with temporary.open('rb') as src,target.open('xb') as dst:
                created=True;shutil.copyfileobj(src,dst)
        except Exception:
            if created:target.unlink(missing_ok=True)
            raise
        progress(100)
    finally:
        if proc and proc.poll() is None:proc.terminate();proc.wait(timeout=10)
        if proc and proc.stdout:proc.stdout.close()
        temporary.unlink(missing_ok=True)

def cleanup_files(*paths):
    for path in paths:
        try:Path(path).unlink(missing_ok=True)
        except OSError:pass
