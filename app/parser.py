import re

CURRENCY = {
    "₽": ["₽", "RUB"],
    "USD": ["USD", "$"],
    "EUR": ["EUR", "€"],
    "KZT": ["KZT", "₸"],
    "UZS": ["UZS", "сум"],
    "TJS": ["TJS", "сомони", "сом"]
}

def parse_sms(text: str) -> dict:
    text_l = text.lower()

    amount = None
    currency = None

    for cur, variants in CURRENCY.items():
        for v in variants:
            m = re.search(rf"(\d+(?:[.,]\d+)?)\s*{re.escape(v)}", text, re.IGNORECASE)
            if m:
                amount = float(m.group(1).replace(",", "."))
                currency = cur
                break
        if currency:
            break

    direction = None
    if any(w in text_l for w in ("списание", "оплата", "покупка", "paid", "debit")):
        direction = "out"
    elif any(w in text_l for w in ("поступление", "зачисление", "received", "credit")):
        direction = "in"

    card = None
    if "****" in text:
        i = text.find("****")
        card = text[i:i+8]

    return {
        "amount": amount,
        "currency": currency,
        "direction": direction,
        "card": card,
        "raw_text": text
    }