from datetime import datetime
from typing import Annotated

from pydantic import Field

from mcp.server.mcpserver import MCPServer

from config import KYIV
from domain import mono, recurring

mcp = MCPServer("mono-tools")

_known_accounts: dict[str, dict] = {}

AccountId = Annotated[str, Field(description=
    "id рахунку або банки, скопійований з відповіді list_accounts. "
    "Не назва картки, не валюта, не номер картки. Значення \"0\" "
    "(дефолтний рахунок) НЕ використовувати: у клієнта кілька рахунків "
    "у різних валютах, і дефолтний майже ніколи не є тим, про який питають.")]

RECURRING_NOTE = ("Кандидати виведено з історії списань за period — це НЕ список «Регулярних "
                  "платежів» із застосунку monobank. Суми — у копійках, відʼємне = списання; "
                  "дати — за Києвом. balance_minor — станом на останній виклик list_accounts. "
                  "floating: true — дата плаває від місяця до місяця, точного прогнозу немає. "
                  "missed: true — за графіком списання вже мало пройти, але його не було: "
                  "серія могла припинитись. Разові й часті покупки сюди не потрапляють.")

PARTIAL_HINT = ("Виписку отримано не за весь період (причина — у stopped_by), кандидати "
                "пораховано з неповної історії: сказати про це користувачу прямо. "
                "Після rate_limited повторювати виклик не раніше ніж за 60 с.")


def _unknown_account(account):
    return mono.fail("unknown_account",
                     f"account={account!r} не належить жодному рахунку цього клієнта",
                     hint="Спершу викликати list_accounts і взяти id звідти")


@mcp.tool()
def list_accounts() -> dict:
    """Крок 1 з 2 для будь-якого запиту про витрати, надходження або баланс.
    Повертає рахунки та банки клієнта monobank разом з їхніми id, валютою і балансом.
    id рахунку неможливо дізнатись жодним іншим способом."""
    resp = mono.client_info()
    if "error" in resp:
        return resp

    data = resp["data"]
    accounts = [{"id": a.get("id"),
                 "type": a.get("type"),
                 "currency": mono.CURRENCIES.get(a.get("currencyCode"), a.get("currencyCode")),
                 "balance_minor": a.get("balance"),
                 "masked_pan": (a.get("maskedPan") or [None])[0]}
                for a in data.get("accounts", [])]
    jars = [{"id": j.get("id"),
             "title": j.get("title"),
             "currency": mono.CURRENCIES.get(j.get("currencyCode"), j.get("currencyCode")),
             "balance_minor": j.get("balance"),
             "goal_minor": j.get("goal")}
            for j in data.get("jars", [])]

    _known_accounts.update({item["id"]: item for item in accounts + jars if item.get("id")})

    return {"accounts": accounts, "jars": jars,
            "note": "balance_minor — у копійках/центах, ділити на 100"}


@mcp.tool()
def get_statement(
    account: AccountId,
    from_ts: Annotated[int, Field(description=
        "Початок періоду. Unix-час у СЕКУНДАХ (10 цифр), не мілісекунди і не рядок з датою.")],
    to_ts: Annotated[int, Field(description=
        "Кінець періоду, Unix-час у секундах. Максимальне вікно — 2682000 с "
        "(31 доба). Довший період розбивати на кілька викликів.")],
) -> dict:
    """Крок 2 з 2. Виписка по ОДНОМУ рахунку monobank за період.
    Викликати лише після list_accounts, взявши id звідти."""
    if account not in _known_accounts:
        return _unknown_account(account)

    resp = mono.statement(account, from_ts, to_ts)
    if "error" in resp:
        return resp

    raw = resp["data"]
    items = [{"time": t["time"], "description": t.get("description"),
              "amount_minor": t.get("amount"), "mcc": t.get("mcc")}
             for t in raw[:150]]

    return {"account": account, "count": len(items), "transactions": items,
            "note": "amount_minor — у копійках, відʼємне значення = витрата; "
                    "time — Unix-час у секундах"}


@mcp.tool()
def recurring_candidates(
    account: AccountId,
    months: Annotated[int, Field(ge=2, le=12, description=
        "Скільки місяців історії розібрати, від зараз назад. Кожен місяць — окремий "
        "запит виписки до monobank з лімітом частоти, тому більше не завжди краще: "
        "за 3 місяці щомісячна серія трапляється тричі.")] = 3,
) -> dict:
    """Крок 2 з 2 для питань про регулярні платежі, підписки й найближчі списання —
    замість get_statement, щоб не тягнути сотні транзакцій. Викликати лише після
    list_accounts, взявши id звідти. Сам забирає виписку за кілька місяців, відкидає
    надходження і групує списання в серії за описом, сумою й числом місяця. Повертає
    кандидатів з історією списань і прогнозом наступного, а не вердикт: це висновок
    з виписки, а не список «Регулярних платежів» із застосунку. Чи серія справді
    регулярна і чи вистачить балансу — вирішувати самому, спираючись на occurrences."""
    if account not in _known_accounts:
        return _unknown_account(account)

    now = datetime.now(KYIV)
    since = recurring.shift_months(now, -months)
    resp = mono.statement_windows(account, int(since.timestamp()), int(now.timestamp()))
    if "error" in resp:
        return resp

    known = _known_accounts[account]
    out = {"account": account,
           "currency": known.get("currency"),
           "balance_minor": known.get("balance_minor"),
           "period": {"from": recurring.stamp(since), "to": recurring.stamp(now)},
           "windows_fetched": resp["windows"],
           "partial": "stopped_by" in resp,
           "candidates": recurring.find_candidates(resp["data"], now),
           "note": RECURRING_NOTE}
    if out["partial"]:
        out["covered_from"] = recurring.stamp(datetime.fromtimestamp(resp["covered_from"], KYIV))
        out["stopped_by"] = resp["stopped_by"]
        out["hint"] = PARTIAL_HINT
    return out


if __name__ == "__main__":
    mcp.run()
