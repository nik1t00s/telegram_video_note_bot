"""Default starts the local panel. Explicit --headless starts Telegram polling."""
def main():
    import sys
    if '--headless' in sys.argv:
        from config import load_token
        from bot_runtime import Runtime
        import asyncio
        runtime=Runtime()
        asyncio.run(runtime.run(load_token(),{'duration':60,'size':640,'crf':20,'allowed_ids':[]}))
    else:
        from main import main as launch
        launch()
if __name__=='__main__':main()
