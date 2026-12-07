from __future__ import annotations
import asyncio
import logging
from pathlib import Path
import tempfile
import threading

from video_processor import convert_to_video_note,probe

MAX_DOWNLOAD=20*1024*1024
MAX_UPLOAD=49*1024*1024
EXTENSIONS={'.mp4','.mov','.mkv','.webm','.gif'}

def media(message):
    for key in ('video','animation','document'):
        value=getattr(message,key,None)
        if value:
            suffix=Path(getattr(value,'file_name','') or '').suffix.lower()
            if key=='document' and suffix not in EXTENSIONS:return None
            return value,suffix if suffix in EXTENSIONS else '.mp4'
    return None

class Runtime:
    def __init__(self,emit=lambda **kwargs:None):
        self.emit=emit;self.thread=None;self.loop=None;self.stop_event=threading.Event();self.convert_cancel=threading.Event();self.stopping=False;self.run_task=None

    def start(self,token,settings):
        if self.thread and self.thread.is_alive():raise ValueError('Бот уже запускается или работает.')
        self.stop_event.clear();self.convert_cancel.clear();self.stopping=False
        self.emit(status='connecting',error=None)
        def run():
            try:asyncio.run(self.run(token,settings))
            except asyncio.CancelledError:self.emit(status='stopped',queued=0,stage='idle')
            except Exception:self.emit(status='error',error='Подключение остановлено. Проверьте токен, сеть и отсутствие другого запущенного экземпляра бота.')
            finally:self.loop=None
        self.thread=threading.Thread(target=run,name='telegram-polling',daemon=False);self.thread.start()

    def stop(self):
        if self.loop and self.run_task and not self.loop.is_closed():self.loop.call_soon_threadsafe(self.run_task.cancel)
        self.stopping=True;self.stop_event.set();self.convert_cancel.set();self.emit(status='stopping' if self.thread and self.thread.is_alive() else 'stopped',queued=0)

    async def process(self,message,bot,settings,status):
        from aiogram.types import FSInputFile
        item=media(message)
        if not item:return
        value,suffix=item
        with tempfile.TemporaryDirectory(prefix='video-note-incoming-') as directory:
            source=Path(directory)/('input'+suffix);output=Path(directory)/'note.mp4'
            try:
                self.emit(stage='download',message='Скачивание входящего видео')
                file=await bot.get_file(value.file_id)
                if not file.file_path or file.file_size and file.file_size>MAX_DOWNLOAD:raise ValueError('Файл превышает лимит скачивания 20 МБ.')
                if self.stop_event.is_set():return
                await bot.download_file(file.file_path,destination=source,timeout=90)
                if source.stat().st_size>MAX_DOWNLOAD:raise ValueError('Файл больше 20 МБ.')
                await status.edit_text('Готовлю кружок…')
                self.emit(stage='convert',message='Обработка входящего видео')
                task=asyncio.create_task(asyncio.to_thread(convert_to_video_note,source,output,max_duration=settings['duration'],size=settings['size'],crf=settings['crf'],cancel=self.convert_cancel))
                # Keep the temp directory alive until our own FFmpeg has finished.
                await asyncio.shield(task)
                if self.stop_event.is_set():return
                if output.stat().st_size>MAX_UPLOAD:raise ValueError('Результат слишком большой для отправки. Уменьшите качество или размер.')
                self.emit(stage='send',message='Отправка кружка')
                info=await asyncio.to_thread(probe,output)
                await message.answer_video_note(video_note=FSInputFile(output),length=settings['size'],duration=min(60,max(1,int(info['duration']))))
                self.emit(completed=1,stage='idle',message='Кружок отправлен')
                try:await status.delete()
                except Exception:pass  # A sent video remains successful even if the status cannot be deleted.
            except asyncio.CancelledError:
                self.convert_cancel.set()
                if 'task' in locals():
                    try:await task
                    except Exception:pass
                raise
            except Exception:
                if self.stop_event.is_set():return
                self.emit(failed=1,stage='idle',message='Не удалось обработать входящее видео')
                try:await status.edit_text('Не удалось обработать или отправить видео. Проверьте формат, лимит 20 МБ и попробуйте позже.')
                except Exception:pass

    async def run(self,token,settings):
        if self.stop_event.is_set():
            self.emit(status='stopped',queued=0,stage='idle');return
        from aiogram import Bot,Dispatcher,F,Router
        from aiogram.filters import CommandStart
        logging.disable(logging.CRITICAL)
        from aiogram.client.session.aiohttp import AiohttpSession
        bot=Bot(token=token,session=AiohttpSession(timeout=20));dispatcher=Dispatcher();router=Router();queue=asyncio.Queue(maxsize=10)
        self.loop=asyncio.get_running_loop();self.run_task=asyncio.current_task()
        from aiogram.methods import GetUpdates
        from aiogram.exceptions import TelegramConflictError,TelegramUnauthorizedError,TelegramNetworkError
        async def observe(make_request,client,method):
            try:
                result=await make_request(client,method)
                if isinstance(method,GetUpdates) and not self.stop_event.is_set():self.emit(status='running',error=None)
                return result
            except (TelegramConflictError,TelegramUnauthorizedError):
                self.emit(error='Telegram отклонил подключение. Проверьте токен и остановите другой экземпляр бота.');self.stop_event.set();raise
            except TelegramNetworkError:
                if isinstance(method,GetUpdates):self.emit(status='connecting',error='Связь с Telegram прервана. Пробуем подключиться снова.')
                raise
        bot.session.middleware.register(observe)
        allowed=set(settings.get('allowed_ids',[]))
        def permitted(message):return not allowed or bool(message.from_user and message.from_user.id in allowed)
        @router.message(CommandStart())
        async def welcome(message):
            if permitted(message):await message.answer('Пришлите MP4, MOV, MKV, WEBM или GIF до 20 МБ. Сделаю квадратный кружок до 60 секунд с обрезкой по центру.')
        @router.message(F.video|F.animation|F.document)
        async def incoming(message):
            if not permitted(message) or self.stop_event.is_set():return
            item=media(message)
            if not item:await message.answer('Поддерживаются MP4, MOV, MKV, WEBM и GIF.');return
            if getattr(item[0],'file_size',0) and item[0].file_size>MAX_DOWNLOAD:await message.answer('Файл больше 20 МБ. Пришлите более короткое или сжатое видео.');return
            if queue.full():await message.answer('Очередь заполнена. Попробуйте позже.');return
            status=await message.answer('Видео принято в очередь.')
            try:queue.put_nowait((message,status));self.emit(queued=queue.qsize())
            except asyncio.QueueFull:
                try:await status.edit_text('Очередь заполнена. Попробуйте позже.')
                except Exception:pass
        dispatcher.include_router(router)
        async def worker():
            while not self.stop_event.is_set():
                message,status=await queue.get()
                self.emit(queued=queue.qsize())
                try:await self.process(message,bot,settings,status)
                finally:queue.task_done()
        tasks=[]
        try:
            identity=await bot.get_me()
            if self.stop_event.is_set():return
            webhook=await bot.get_webhook_info()
            if webhook.url:raise ValueError('У бота настроен webhook. Удалите его отдельно перед polling.')
            self.emit(status='running',username=identity.username,error=None)
            worker_task=asyncio.create_task(worker());tasks.append(worker_task)
            polling=asyncio.create_task(dispatcher.start_polling(bot,handle_signals=False,close_bot_session=False,allowed_updates=['message'],tasks_concurrency_limit=16))
            tasks.append(polling)
            while not self.stop_event.is_set() and not polling.done():await asyncio.sleep(.1)
            if polling.done():await polling
        finally:
            self.convert_cancel.set()
            for task in tasks:task.cancel()
            await asyncio.gather(*tasks,return_exceptions=True)
            await bot.session.close()
            self.emit(status='stopped',queued=0,stage='idle')
