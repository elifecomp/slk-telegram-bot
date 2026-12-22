import asyncio
import logging
from aiogram import Bot, Dispatcher
from config import BOT_TOKEN
from handlers import get_main_router
from handlers.client_portal import get_client_reply_keyboard
from services.clients_db import list_unnotified_clients, mark_access_notified
from services.panel_tg_access import get_panel_tg_ids
from services.panel_backup import daily_backup_loop
from services.traffic_exhausted_watcher import watch_exhausted_traffic_loop
from services.subscription_status_watcher import watch_subscription_status_loop
from services.tariff_change_watcher import watch_tariff_change_loop
from services.expiry_reminder_watcher import watch_expiry_reminder_loop
from services.low_traffic_watcher import watch_low_traffic_loop
from services.daily_summary_watcher import watch_daily_summary_loop
from services.inbound_change_watcher import watch_inbound_change_loop
from services.git_update_watcher import watch_git_update_loop
from services.panel_release_watcher import watch_panel_release_loop


async def watch_panel_access_loop(bot: Bot, interval_seconds: int = 30) -> None:
    logger = logging.getLogger("panel_access_watcher")
    while True:
        try:
            await asyncio.sleep(interval_seconds)
            pending = list_unnotified_clients()
            if not pending:
                continue

            panel_ids = await get_panel_tg_ids(force_refresh=True)
            if not panel_ids:
                continue

            for client in pending:
                raw_tg = client.get("telegram_id")
                try:
                    tg_int = int(raw_tg)
                except (TypeError, ValueError):
                    continue

                if tg_int in panel_ids:
                    mark_access_notified(tg_int, notified=True)
                    from html import escape
                    raw_client_name = str(client.get("name") or client.get("login") or "Клиент").strip()
                    client_name = escape(raw_client_name)
                    try:
                        await bot.send_message(
                            chat_id=tg_int,
                            text=(
                                "✅ <b>ДОСТУП ОТКРЫТ</b>\n"
                                "━━━━━━━━━━━━━━━━━━━━\n"
                                f"Добро пожаловать, <b>{client_name}</b>!\n"
                                "В новый обновлённый Telegram-бот от разработчика <b>SLK</b>.\n\n"
                                "🚀 <b>Встречайте новый бот!!!</b>\n"
                                "Ваш Telegram ID найден в панели, личный кабинет активирован."
                            ),
                            reply_markup=get_client_reply_keyboard(include_back_admin=False),
                            parse_mode="HTML",
                        )
                    except Exception as exc:
                        logger.warning("Не удалось отправить уведомление клиенту %s: %s", tg_int, exc)
        except asyncio.CancelledError:
            break
        except Exception as exc:
            logger.warning("Ошибка в фоновой проверке доступа 3X-UI: %s", exc)


async def main():
    logging.basicConfig(level=logging.INFO)
    bot = Bot(token=BOT_TOKEN)
    dp = Dispatcher()
    @dp.update.outer_middleware()
    async def _block_banned_users_mw(handler, event, data):
        user = getattr(event, "from_user", None)
        if user is None:
            for attr in ("message", "callback_query"):
                sub = getattr(event, attr, None)
                if sub is not None and getattr(sub, "from_user", None) is not None:
                    user = sub.from_user
                    break
        uid = getattr(user, "id", None) if user is not None else None
        if uid is not None:
            from services.clients_db import BLOCKED_BAN_TEXT, is_admin_user, is_user_blocked
            if not is_admin_user(uid) and is_user_blocked(uid):
                cb = getattr(event, "callback_query", None)
                msg = getattr(event, "message", None)
                if cb is not None:
                    try:
                        await cb.answer(BLOCKED_BAN_TEXT, show_alert=True)
                    except Exception:
                        pass
                    return None
                if msg is not None:
                    try:
                        await msg.answer(BLOCKED_BAN_TEXT)
                    except Exception:
                        pass
                    return None
                return None
        return await handler(event, data)

    dp.include_router(get_main_router())

    watcher_task = asyncio.create_task(watch_panel_access_loop(bot, interval_seconds=120))
    backup_task = asyncio.create_task(daily_backup_loop(bot))
    traffic_task = asyncio.create_task(watch_exhausted_traffic_loop(bot, interval_seconds=120))
    sub_status_task = asyncio.create_task(watch_subscription_status_loop(bot, interval_seconds=180))
    tariff_task = asyncio.create_task(watch_tariff_change_loop(bot, interval_seconds=60))
    expiry_task = asyncio.create_task(watch_expiry_reminder_loop(bot, interval_seconds=300))
    low_traffic_task = asyncio.create_task(watch_low_traffic_loop(bot, interval_seconds=180))
    daily_summary_task = asyncio.create_task(watch_daily_summary_loop(bot, poll_seconds=60))
    inbound_change_task = asyncio.create_task(watch_inbound_change_loop(bot, interval_seconds=180))
    git_update_task = asyncio.create_task(watch_git_update_loop(bot, poll_seconds=120))
    panel_release_task = asyncio.create_task(watch_panel_release_loop(bot, interval_seconds=3600))
    try:
        await bot.delete_webhook(drop_pending_updates=True)
        await dp.start_polling(bot)
    finally:
        watcher_task.cancel()
        backup_task.cancel()
        traffic_task.cancel()
        sub_status_task.cancel()
        tariff_task.cancel()
        expiry_task.cancel()
        low_traffic_task.cancel()
        daily_summary_task.cancel()
        inbound_change_task.cancel()
        git_update_task.cancel()
        panel_release_task.cancel()
        await asyncio.gather(watcher_task, backup_task,
            traffic_task,
            sub_status_task,
            tariff_task,
            expiry_task,
            low_traffic_task, panel_release_task, return_exceptions=True)


if __name__ == "__main__":
    asyncio.run(main())
