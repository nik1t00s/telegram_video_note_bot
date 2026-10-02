from pathlib import Path
from types import SimpleNamespace
import pytest
import video_processor as processor

@pytest.mark.parametrize("duration",["NaN","Infinity","0","-10"])
def test_nonfinite_durations_are_rejected(monkeypatch,duration):
    monkeypatch.setattr(processor,"_ensure_tool_available",lambda *a:None)
    monkeypatch.setattr(processor,"_run_command",lambda *a:SimpleNamespace(stdout='{"format":{"duration":"'+duration+'"}}'))
    with pytest.raises(processor.VideoProcessingError): processor.get_video_duration(Path("input.mp4"))

@pytest.mark.parametrize("options",[{"size":639},{"max_duration":0},{"crf":52}])
def test_invalid_encoding_settings_are_rejected(options):
    with pytest.raises(processor.VideoProcessingError): processor.convert_to_video_note(Path("input.mp4"),Path("output.mp4"),**options)

def test_real_ffmpeg_conversion(tmp_path):
    import subprocess,json,shutil
    if not shutil.which('ffmpeg'): pytest.skip('FFmpeg is not installed')
    source=tmp_path/'source.mp4'; target=tmp_path/'nested'/'note.mp4'
    subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','color=c=blue:s=320x180:r=24:d=1','-c:v','libx264','-pix_fmt','yuv420p',str(source)],check=True)
    processor.convert_to_video_note(source,target,size=128)
    result=subprocess.run(['ffprobe','-v','error','-show_streams','-of','json',str(target)],check=True,capture_output=True,text=True)
    video=next(s for s in json.loads(result.stdout)['streams'] if s['codec_type']=='video')
    assert (video['width'],video['height'])==(128,128)
    assert 0.9 <= processor.get_video_duration(target) <= 1.2
