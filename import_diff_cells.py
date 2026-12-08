# -*- coding: utf-8 -*-
"""Обратная операция к `export_changes.py`: прочитать поячеечный (diff) JSON
`[{"id","lb","val"}, ...]` и записать его как плоскую таблицу `id | lb | val`
(одна строка JSON-списка -> одна строка таблицы) на ТЕКУЩИЙ активный лист.

Путь к файлу читается из ячейки A1 активного листа (сам A1 не трогается — можно
поправить путь и перезапустить макрос как "обновление"). Таблица пишется начиная
со строки 2: заголовки `id`/`lb`/`val` в строке 2, записи с строки 3. `val:
null` (DELETE) отображается пустой ячейкой, как и везде в этих макросах — не
текстом "None"/"null". Повторный запуск с файлом с меньшим числом записей не
оставляет "хвостов" от предыдущего импорта (см. `common.write_table`).

Для колоночного формата, выгружаемого `export_full.py`/`export_diff.py`, —
используй `import_full.py`; этот макрос ожидает именно JSON-массив и откажется
от JSON-объекта (сошлётся на `import_full`).
"""
import inspect
import logging
import os
import sys

_SCRIPT_DIR = os.path.dirname(inspect.getfile(inspect.currentframe()))
if _SCRIPT_DIR not in sys.path:
    sys.path.insert(0, _SCRIPT_DIR)

import common

TABLE_START_ROW = 1  # строка 2 (0-based) -- A1 остаётся путём к файлу
_HEADERS = ("id", "lb", "val")


def import_diff_cells(*_args):
    common.setup_logging()
    logging.info("import_diff_cells: старт")
    try:
        doc = XSCRIPTCONTEXT.getDocument()  # noqa: F821
        sheet = common.active_sheet(doc)

        path = sheet.getCellByPosition(0, 0).getString().strip()
        if not path:
            logging.error("A1 пуст — укажи путь к JSON-файлу")
            return
        if not os.path.isfile(path):
            logging.error("файл не найден: %s", path)
            return

        data = common.read_json_file(path)
        if not isinstance(data, list):
            logging.error(
                "%s — не поячеечный (diff) формат (верхний уровень не массив); "
                "для колоночного формата используй import_full", path,
            )
            return
        if not data:
            logging.warning("%s — пустой список, нечего записывать", path)
            return

        rows = []
        for i, rec in enumerate(data):
            if not isinstance(rec, dict):
                logging.error("%s — запись %d не объект: %r", path, i, rec)
                return
            rows.append([rec.get("id"), rec.get("lb"), rec.get("val")])

        common.write_table(sheet, _HEADERS, rows, start_row=TABLE_START_ROW)
        logging.info("%s — записано %d записей", path, len(rows))
    except Exception:
        logging.exception("import_diff_cells: сбой")
        raise


g_exportedScripts = (import_diff_cells,)
