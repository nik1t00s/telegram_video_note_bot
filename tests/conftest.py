from pathlib import Path
import sys,pytest,subprocess
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

@pytest.fixture(autouse=True)
def no_telegram_network(monkeypatch):
    from aiogram import Bot
    async def forbidden(*args,**kwargs):raise AssertionError('Telegram network is forbidden in tests')
    monkeypatch.setattr(Bot,'get_me',forbidden)
    monkeypatch.setattr(Bot,'get_file',forbidden)
    monkeypatch.setattr(Bot,'send_video_note',forbidden)

@pytest.fixture
def clip(tmp_path):
    source=tmp_path/'own.mp4'
    subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','testsrc2=size=192x108:rate=24:duration=1.5','-f','lavfi','-i','sine=frequency=440:duration=1.5','-c:v','libx264','-pix_fmt','yuv420p','-c:a','aac','-shortest',str(source)],check=True,creationflags=0x08000000)
    return source
