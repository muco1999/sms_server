import re

CURRENCY = {
    "RUB": ["₽", "RUB", "р", "руб"],
    "USD": ["USD", "$"],
    "EUR": ["EUR", "€"],
    "KZT": ["KZT", "₸"],
    "UZS": ["UZS", "сум"],
    "TJS": ["TJS", "сомони", "сом"],
}

IN_WORDS = (
    "поступление",
    "зачисление",
    "received",
    "credit",
    "перевод",
    "пополнение",
)

OUT_WORDS = (
    "списание",
    "оплата",
    "покупка",
    "paid",
    "debit",
)


def parse_sms(text: str) -> dict:
    text_l = text.lower()

    amount = None
    currency = None

    # -------------------------
    # 1️⃣ Поиск суммы + валюты
    # -------------------------
    for cur, variants in CURRENCY.items():
        for v in variants:
            # 159р
            m = re.search(
                rf"(\d+(?:[.,]\d+)?)\s*{re.escape(v)}",
                text,
                re.IGNORECASE,
            )
            if m:
                amount = float(m.group(1).replace(",", "."))
                currency = cur
                break
        if currency:
            break

    # fallback: если формат "159р" без пробела
    if amount is None:
        m = re.search(r"(\d+(?:[.,]\d+)?)(?=\s?[р₽])", text, re.IGNORECASE)
        if m:
            amount = float(m.group(1).replace(",", "."))
            currency = "RUB"

    # -------------------------
    # 2️⃣ Определение направления
    # -------------------------
    direction = None

    if any(w in text_l for w in OUT_WORDS):
        direction = "out"
    elif any(w in text_l for w in IN_WORDS):
        direction = "in"

    # -------------------------
    # 3️⃣ Карта (****1234)
    # -------------------------
    card = None
    m = re.search(r"\*{4}\d{4}", text)
    if m:
        card = m.group(0)

    # -------------------------
    # 4️⃣ Return остаётся тем же
    # -------------------------
    return {
        "amount": amount,
        "currency": currency,
        "direction": direction,
        "card": card,
        "raw_text": text,
    }
