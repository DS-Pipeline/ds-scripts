# -*- coding: utf-8 -*-
"""Выгрузка ТОЛЬКО измененных ячеек из вкладки `user` Excel-файла, выгруженного
веб-мордой ds-webui -- в разреженном (поячеечном) JSON-формате.

Как и `export_diff.py`, сравнивает вкладку `user` (правит пользователь) с
вкладкой `system` (эталон, не трогается) и выгружает только то, что
пользователь создал или изменил -- правила отбора строк те же (см. таблицу в
`export_diff.py`). Отличие -- в ФОРМАТЕ выгрузки:

  `export_diff.py`   -- колоночный {header: [значения]}: если хоть одна
                        ячейка строки изменилась, вся строка уезжает по всем
                        своим изменённым столбцам целиком (см. ограничение
                        колоночного формата в README.md) -- неизменённые
                        ячейки в такой строке уезжают повторной записью того
                        же значения;
  `export_changes.py` (этот файл) -- список записей `{"id", "lb", "val"}`,
                        строго одна запись на одну реально изменённую/новую
                        ячейку. `ds load`/`ds upload` различают два формата
                        автоматически по форме JSON (`dict` -> полный,
                        `list` -> этот, см. `docs/reference/diff-format.md`
                        в `ds`).

Почему это важно, а не просто экономия места: колоночный формат при записи
неизменённой ячейки создаёт для неё новую транзакцию с текущим `dt`, хотя
значение не менялось. Этот фиктивный `dt` -- вход для вышестоящего слоя
разрешения коллизий между источниками (каждый пользователь ds-webui --
отдельный источник `ds`; сравнение источников по весу `p` и `dt` их последней
транзакции -- вне `ds`, отдельный проект уровня выше, не этот репозиторий).
Там фиктивно обновлённый `dt` одного пользователя может перевесить реально
более новое изменение того же показателя другим пользователем, если его
выгрузка легла раньше по времени, но позже по факту редактирования.
Поячеечный формат выгружает только то, что пользователь действительно тронул
-- посторонние показатели никакого нового `dt` не получают.

Ничего не изменилось -> файл не создаётся. Строки сопоставляются по ключевому
столбцу (позиция 0 листа `user`, либо `KEY_COLUMN`). Прочий разбор листа --
как в `export_full`/`export_diff` (пустой/дублирующийся заголовок
пропускается).
"""
import inspect
import logging
import os
import sys

_SCRIPT_DIR = os.path.dirname(inspect.getfile(inspect.currentframe()))
if _SCRIPT_DIR not in sys.path:
    sys.path.insert(0, _SCRIPT_DIR)

import common
from export_diff import USER_SHEET, SYSTEM_SHEET, KEY_COLUMN, _same  # noqa: F401 (reused as-is)


def diff_cells(user_headers, user_cols, sys_cols, key_header):
    """Чистая функция: два разобранных листа -> список {"id","lb","val"},
    по одной записи на каждую реально изменённую/новую ячейку. Правила отбора
    строк/столбцов -- те же, что в `export_diff.diff_columns`; разница только
    в granularity результата (поячеечно, а не по строке/столбцу целиком)."""
    sys_keys = [common.cell_str(k) for k in sys_cols.get(key_header, [])]
    sys_row = {k: i for i, k in enumerate(sys_keys)}
    data_headers = [h for h in user_headers if h != key_header]

    records = []
    for ui, raw_key in enumerate(user_cols[key_header]):
        k = common.cell_str(raw_key)
        if k == "":
            continue
        if k not in sys_row:
            logging.info("новый идентификатор %r — пропущен", k)
            continue
        si = sys_row[k]
        for h in data_headers:
            u = user_cols[h][ui]
            if h not in sys_cols:
                if u == "":           # пустая ячейка нового столбца — не изменение
                    continue
                records.append({"id": k, "lb": h, "val": u})
            elif not _same(u, sys_cols[h][si]):
                records.append({"id": k, "lb": h, "val": u})
    return records


def export_changes(*_args):
    common.setup_logging()
    logging.info("export_changes: старт")
    try:
        doc = XSCRIPTCONTEXT.getDocument()  # noqa: F821
        sheets = doc.getSheets()
        if sheets.Count < 2:
            logging.error("нужны обе вкладки (user и system) — выгрузка отменена")
            return

        user_headers, user_cols = common.sheet_columns(common.get_sheet(sheets, USER_SHEET, 0))
        _sys_headers, sys_cols = common.sheet_columns(common.get_sheet(sheets, SYSTEM_SHEET, 1))

        if not user_headers:
            logging.warning("вкладка user пуста — ничего не выгружено")
            return

        key_header = KEY_COLUMN or user_headers[0]
        if key_header not in user_cols:
            logging.error("ключевой столбец %r не найден на вкладке user", key_header)
            return
        if key_header not in sys_cols:
            logging.error("ключевой столбец %r не найден на вкладке system", key_header)
            return

        records = diff_cells(user_headers, user_cols, sys_cols, key_header)
        if not records:
            logging.info("изменений не найдено — файл не создан")
            return

        common.write_json(records)
        logging.info("выгружено: %d изменённых ячеек", len(records))
    except Exception:
        logging.exception("export_changes: сбой")
        raise


g_exportedScripts = (export_changes,)
