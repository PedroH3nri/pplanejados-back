from datetime import UTC, date, datetime
from unittest.mock import patch

from app.shared import datas


def test_hoje_e_o_dia_de_brasilia_mesmo_depois_das_21h():
    """Às 22h de Brasília (1h em UTC do dia seguinte) ainda é o mesmo dia."""
    with patch.object(datas, "agora_utc", return_value=datetime(2026, 12, 3, 1, 0, tzinfo=UTC)):
        assert datas.hoje() == date(2026, 12, 2)
    with patch.object(datas, "agora_utc", return_value=datetime(2026, 12, 3, 3, 0, tzinfo=UTC)):
        assert datas.hoje() == date(2026, 12, 3)
