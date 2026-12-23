from datetime import date, timedelta, timezone

from app.shared.entidade import agora_utc

# O servidor roda em UTC; o dia do negócio é o de Brasília (entre 21h e 0h já seria amanhã em UTC).
FUSO = timezone(timedelta(hours=-3), "Brasília")


def hoje() -> date:
    """Data de hoje no horário de Brasília."""
    return agora_utc().astimezone(FUSO).date()
