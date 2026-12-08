# -*- coding: utf-8 -*-
"""Обратная операция к `export_full.py`: прочитать колоночный JSON
`{header: [values, ...]}` и записать его как таблицу на ТЕКУЩИЙ активный лист.

Путь к файлу читается из ячейки A1 активного листа (сам A1 не трогается — можно
поправить путь и перезапустить макрос как "обновление"). Таблица пишется начиная
со строки 2: заголовки в строке 2, данные с строки 3. Повторный запуск с файлом,
в котором меньше строк/столбцов, не оставляет "хвостов" от предыдущего импорта
(см. `common.write_table`).

Для поячеечного (diff) формата, выгружаемого `export_changes.py`, — используй
`import_diff_cells.py`; этот макрос ожидает именно колоночный JSON-объект и
откажется от JSON-массива (сошлётся на `import_diff_cells`).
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


def import_full(*_args):
    common.setup_logging()
    logging.info("import_full: старт")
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
        if not isinstance(data, dict):
            logging.error(
                "%s — не колоночный формат (верхний уровень не объект); "
                "для поячеечного (diff) формата используй import_diff_cells", path,
            )
            return
        if not data:
            logging.warning("%s — пустой объект, нечего записывать", path)
            return

        headers = list(data.keys())
        lengths = {len(v) for v in data.values()}
        if len(lengths) > 1:
            logging.error(
                "%s — столбцы разной длины: %s", path,
                {h: len(data[h]) for h in headers},
            )
            return
        n_rows = lengths.pop() if lengths else 0

        rows = [[data[h][i] for h in headers] for i in range(n_rows)]
        common.write_table(sheet, headers, rows, start_row=TABLE_START_ROW)
        logging.info("%s — записано %d строк x %d столбцов", path, n_rows, len(headers))
    except Exception:
        logging.exception("import_full: сбой")
        raise


g_exportedScripts = (import_full,)
