"""Handlers for the NBA Metrics Knowledge Hub and Glossary."""
from aiogram import Router

from bot.filters import InlineMagicFilter
import logging

from aiogram import F
from aiogram.filters import Command
from aiogram.types import CallbackQuery, Message

from bot.analytics.glossary import get_metric_explanation
from bot.glossary.keyboards import (
    GlossaryNavCallback,
    get_glossary_overview_kb,
    get_metric_detail_kb,
)
from bot.schemas.glossary import MetricExplanationDTO
from bot.services.handler_services import HandlerServices

logger = logging.getLogger(__name__)

router = Router(name="glossary_router")


def format_glossary_hub() -> str:
    """Format intro screen for the metrics knowledge hub."""
    return (
        "💡 <b>Справка по статам: Разбор баскетбольных терминов и метрик</b>\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "Официальные стандарты NBA и Basketball-Reference.\n\n"
        "В современной баскетбольной аналитике базовый бокс-скор (PTS/REB/AST) "
        "не дает полного представления об эффективности игрока. Настоящий импакт "
        "измеряется через метрики скоринг-эффективности (TS%, eFG%), комплексную "
        "продуктивность (Game Score), контроль мяча (AST/TOV) и влияние на команду (+/-, On/Off Diff).\n\n"
        "Оценки показателей: границы — 25-й и 75-й перцентили квалифицированных игроков выбранного сезона; равенство границе относится к среднему уровню. При неполной выборке оценки не показываются. Высокая нагрузка не означает высокую эффективность.\n\n"
        "Средние за сезон: проценты и отношения — из суммарных компонентов; показатели за матч — по участиям. "
        "PER/BPM и подобные ориентиры — по минутам; WS/VORP — по уникальным игрокам. "
        "Позиции берутся из выбранного сезона. Расчётные ориентиры не являются официальными средними NBA.\n\n"
        "<i>Выберите показатель ниже для детального разбора формулы, бенчмарков и исторических ограничений:</i>"
    )


def format_metric_detail(metric: MetricExplanationDTO) -> str:
    """Format single metric detailed card."""
    lines = [
        f"📖 <b>{metric.title}</b>",
        f"Код метрики: <code>{metric.code}</code>",
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━",
        f"📝 <b>Что показывает:</b>\n{metric.short_desc}",
        "",
        f"📐 <b>Формула расчета:</b>\n<code>{metric.formula}</code>",
        "",
        f"🎯 <b>Ориентиры и бенчмарки лиги:</b>\n{metric.benchmark}",
    ]
    if metric.era_note:
        lines.extend(
            [
                "",
                f"⏳ <b>Исторический контекст и эры:</b>\n<i>{metric.era_note}</i>",
            ]
        )
    return "\n".join(lines)


@router.message(Command("glossary"))
@router.message(
    InlineMagicFilter(F.text.in_(
        [
            "💡 Справка по статам",
            "📚 База знаний / Глоссарий",
            "/glossary",
            "Глоссарий",
            "База знаний",
        ]
    ))
)
async def handle_glossary_command(message: Message) -> None:
    """Handle /glossary command or menu button click."""
    text = format_glossary_hub()
    kb = get_glossary_overview_kb()
    await message.answer(text=text, reply_markup=kb)


@router.callback_query(GlossaryNavCallback.filter())
async def handle_glossary_callback(
    callback: CallbackQuery,
    callback_data: GlossaryNavCallback,
) -> None:
    """Handle interactive transitions inside glossary."""
    action = callback_data.action
    code = callback_data.code
    back_player_id = callback_data.back_player_id
    back_to = callback_data.back_to

    if back_player_id == 0 and back_to.startswith("ai_season_"):
        try:
            p_parts = back_to.split("_")
            if len(p_parts) >= 3 and p_parts[2].isdigit():
                back_player_id = int(p_parts[2])
        except (IndexError, ValueError):
            pass

    await callback.answer()

    if action in ("list", "hub"):
        text = format_glossary_hub()
        kb = get_glossary_overview_kb(back_player_id=back_player_id, back_to=back_to)
        if callback.message:
            await callback.message.edit_text(text=text, reply_markup=kb)

    elif action == "detail":
        metric = get_metric_explanation(code)
        if not metric:
            await callback.answer("Метрика не найдена в глоссарии.", show_alert=True)
            return

        text = format_metric_detail(metric)
        kb = get_metric_detail_kb(
            code=code, back_player_id=back_player_id, back_to=back_to
        )
        if callback.message:
            await callback.message.edit_text(text=text, reply_markup=kb)


@router.callback_query(InlineMagicFilter(F.data.startswith("glossary:"), callback_prefixes=('glossary:',)))
async def handle_glossary_raw_callback(callback: CallbackQuery) -> None:
    """Handle raw glossary callback (e.g. glossary:hub, glossary:hub:ai_season_..., or glossary:ORTG_DRTG)."""
    raw_data = callback.data or ""
    parts = raw_data.split(":", 2)
    sub = parts[1] if len(parts) > 1 else ""

    if sub == "hub":
        back_to = parts[2] if len(parts) > 2 else ""
        back_player_id = 0
        if back_to.startswith("ai_season_"):
            try:
                p_parts = back_to.split("_")
                if len(p_parts) >= 3 and p_parts[2].isdigit():
                    back_player_id = int(p_parts[2])
            except (IndexError, ValueError):
                pass
        elif back_to.isdigit():
            back_player_id = int(back_to)

        text = format_glossary_hub()
        kb = get_glossary_overview_kb(back_player_id=back_player_id, back_to=back_to)
        await callback.answer()
        if callback.message:
            await callback.message.edit_text(text=text, reply_markup=kb)
        return

    code = raw_data.split(":", 1)[1] if ":" in raw_data else ""
    metric = get_metric_explanation(code)
    await callback.answer()
    if not metric:
        await callback.answer("Метрика не найдена в глоссарии.", show_alert=True)
        return

    text = format_metric_detail(metric)
    kb = get_metric_detail_kb(code=code)
    if callback.message:
        await callback.message.edit_text(text=text, reply_markup=kb)


@router.callback_query(InlineMagicFilter(F.data.startswith("cmpback:"), callback_prefixes=('cmpback:',)))
async def handle_compare_glossary_return(
    callback: CallbackQuery, *, services: HandlerServices
) -> None:
    from bot.comparison.handlers import render_and_send_comparison
    from bot.comparison.navigation_context import unpack_context

    try:
        context = unpack_context((callback.data or "").split(":", 1)[1])
    except (ValueError, IndexError):
        await callback.answer(
            "Не удалось восстановить сравнение. Откройте его заново.", show_alert=True
        )
        return
    await callback.answer()
    if callback.message:
        await render_and_send_comparison(
            callback.message, **context, is_edit=True, services=services
        )
