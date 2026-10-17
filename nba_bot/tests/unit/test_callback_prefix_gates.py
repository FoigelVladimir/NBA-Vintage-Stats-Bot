import pytest
from aiogram import Router
from aiogram.dispatcher.event.bases import UNHANDLED
from aiogram.filters.callback_data import CallbackData, CallbackQueryFilter
from aiogram.types import CallbackQuery, User

from bot.filters import install_callback_prefix_gates


class Number(CallbackData, prefix='number'):
    value: int


class Other(CallbackData, prefix='other'):
    value: int


class Empty(CallbackData, prefix='empty'):
    pass


def query(data):
    return CallbackQuery(id='1', chat_instance='fixture', data=data,
                         from_user=User(id=7, is_bot=False, first_name='Fixture'))


async def value(event, callback_data):
    return getattr(callback_data, 'value', 'empty')


@pytest.mark.asyncio
async def test_prefix_gate_keeps_validation_zero_field_callbacks_and_idempotence():
    router = Router()
    router.callback_query.register(value, Number.filter())
    router.callback_query.register(value, Empty.filter())
    install_callback_prefix_gates([router])
    install_callback_prefix_gates([router])
    assert len(router.callback_query._handler.filters) == 1
    assert await router.propagate_event('callback_query', query(Number(value=7).pack())) == 7
    assert await router.propagate_event('callback_query', query(Empty().pack())) == 'empty'
    assert await router.propagate_event('callback_query', query('number:invalid')) is UNHANDLED
    assert await router.propagate_event('callback_query', query(None)) is UNHANDLED


@pytest.mark.asyncio
@pytest.mark.parametrize('kind', ['legacy', 'child'])
async def test_later_legacy_handlers_and_children_keep_their_routes(kind):
    parent = Router()
    parent.callback_query.register(value, Number.filter())
    install_callback_prefix_gates([parent])
    if kind == 'legacy':
        async def legacy(event):
            return 'legacy'
        parent.callback_query.register(legacy)
        expected = 'legacy'
    else:
        child = Router()
        child.callback_query.register(value, Other.filter())
        parent.include_router(child)
        expected = 9
    assert await parent.propagate_event('callback_query', query('other:9')) == expected


@pytest.mark.asyncio
async def test_custom_unpacker_can_still_accept_legacy_alias():
    class Alias(CallbackData, prefix='alias'):
        value: int

        @classmethod
        def unpack(cls, data):
            return cls(value=7) if data == 'legacy' else super().unpack(data)

    router = Router()
    router.callback_query.register(value, Alias.filter())
    install_callback_prefix_gates([router])
    assert not getattr(router.callback_query, '_nba_typed_prefix_gate', None)
    assert await router.propagate_event('callback_query', query('legacy')) == 7


@pytest.mark.asyncio
async def test_unrelated_callback_skips_typed_filter_work(monkeypatch):
    router = Router()
    router.callback_query.register(value, Number.filter())
    install_callback_prefix_gates([router])
    calls = []
    original = CallbackQueryFilter.__call__

    async def counted(self, *args, **kwargs):
        calls.append(True)
        return await original(self, *args, **kwargs)

    monkeypatch.setattr(CallbackQueryFilter, '__call__', counted)
    assert await router.propagate_event('callback_query', query('other:9')) is UNHANDLED
    assert not calls
    assert await router.propagate_event('callback_query', query('number:7')) == 7
    assert calls == [True]


@pytest.mark.asyncio
async def test_audited_legacy_gate_preserves_predicate_and_exact_routes(monkeypatch):
    from aiogram import F
    from bot.filters import InlineMagicFilter

    router = Router()
    async def legacy(event):
        return event.data
    router.callback_query.register(value, Number.filter())
    router.callback_query.register(legacy, InlineMagicFilter(
        F.data.startswith('legacy:') & F.data.endswith('ok'), callback_prefixes=('legacy:',)))
    router.callback_query.register(legacy, InlineMagicFilter(
        F.data.in_(['home']), callback_prefixes=(), callback_exact=('home',)))
    install_callback_prefix_gates([router])
    assert router.callback_query._nba_typed_prefix_gate is not None
    assert await router.propagate_event('callback_query', query('legacy:ok')) == 'legacy:ok'
    assert await router.propagate_event('callback_query', query('legacy:invalid')) is UNHANDLED
    assert await router.propagate_event('callback_query', query('home')) == 'home'
    assert await router.propagate_event('callback_query', query('number:invalid')) is UNHANDLED
    calls = []
    original = InlineMagicFilter.__call__
    async def counted(self, *args, **kwargs):
        calls.append(True)
        return await original(self, *args, **kwargs)
    monkeypatch.setattr(InlineMagicFilter, '__call__', counted)
    assert await router.propagate_event('callback_query', query('other:7')) is UNHANDLED
    assert not calls
