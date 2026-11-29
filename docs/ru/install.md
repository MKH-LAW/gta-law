# Установка

[English](../install.md) · **Русский**

> Сокращённый перевод английского файла `docs/install.md` по состоянию на коммит `fb2b65a`.
> Подробности (таблица неполадок, протокол проверки, опции установщика) — в английском оригинале; если он
> изменился позже, ориентируйтесь на него и сообщите о расхождении.

Эта страница ведёт от пустого компьютера к рабочей копии с демонстрационным хранилищем, а затем к вашему
собственному хранилищу. Быть разработчиком не нужно, но придётся вставлять несколько команд в терминал.

> Инструменты — вспомогательные средства для человека, который решает, подписывает и подаёт. Это не юридическая
> консультация. Ваши документы никуда не отправляются: единственное обращение к сети — загрузка пакетов `pip`
> во время установки.

## 1. Что нужно заранее

| Нужно | Проверка | Если нет |
|---|---|---|
| Терминал | macOS: приложение «Терминал»; Linux: любой терминал | |
| Git | `git --version` | macOS: `xcode-select --install` или `brew install git`; Debian/Ubuntu: `sudo apt install git` |
| Python 3.11 или новее | `python3 --version` | macOS: `brew install python`; Debian/Ubuntu: `sudo apt install python3 python3-venv` |

Windows напрямую не поддерживается (часть извлечения текста требует POSIX-системы); используйте WSL с Ubuntu.
Программы для PDF и OCR для начала не нужны: поставьте их на шаге 4, когда захотите читать свои PDF и сканы.

## 2. Код и установщик

```bash
git clone https://github.com/MKH-LAW/gta-law.git gta-law
cd gta-law
scripts/install.sh
```

Пока репозиторий закрыт, нужен доступ к нему или копия папки от владельца. Скрипт находит Python 3.11+ с
полнотекстовым поиском SQLite, создаёт виртуальное окружение `.venv/` (удаление папки отменяет установку),
ставит пакеты из `pyproject.toml` и перечисляет найденные и недостающие внешние программы с точной командой
установки. Он никогда не вызывает `sudo`: команду, которую он напечатает, вы запускаете сами.

В каждом новом терминале:

```bash
cd gta-law
source .venv/bin/activate
```

## 3. Проверка

```bash
scripts/check.sh
```

Запускаются тесты, проверка стиля и сканер конфиденциальности; в конце должно быть `ALL CHECKS PASSED`.
Сканер может искать и ваши запрещённые слова (имена, номера дел): положите их в файл **вне** этой папки, по
одному в строке, и запустите `GTA_PRIVACY_DENYLIST=/путь/к/файлу scripts/check.sh`.

## 4. Программы для своих PDF и сканов

Ставьте только то, что `install.sh` назвал недостающим.

| Система | Команда |
|---|---|
| macOS (Homebrew) | `brew install poppler tesseract tesseract-lang` |
| Debian/Ubuntu | `sudo apt install poppler-utils tesseract-ocr tesseract-ocr-rus tesseract-ocr-eng` |
| необязательно: `.doc`/`.odt` | macOS `brew install --cask libreoffice`; Debian/Ubuntu `sudo apt install libreoffice-core libreoffice-writer` |

Затем запустите `scripts/install.sh` ещё раз (это безопасно) и убедитесь, что в каждой строке стоит `ok`.

## 5. Демонстрационное хранилище

Работайте на копии, чтобы оригинал остался чистым:

```bash
cp -R examples/demo-vault ~/demo-vault
export GTA_VAULT_ROOT=~/demo-vault
python tools/build_court_graph_registry.py --no-duckdb --no-parquet
python tools/build_local_court_index.py --no-duckdb --no-parquet
python tools/obsidian_court_cli.py search "жалоба"
python tools/obsidian_court_cli.py deadlines --bucket all
```

Вы должны увидеть три документа в поиске и три контрольные точки. Дальше — [быстрый старт](quickstart.md).

## 6. Ваше собственное хранилище

1. Скопируйте пустой шаблон в приватное место **вне** репозитория:
   `cp -R templates/vault ~/my-vault` и `cp AGENTS.md ~/my-vault/AGENTS.md`.
2. Положите оригиналы в `~/my-vault/raw/sources/` (или задайте `GTA_SOURCES_ROOT`). Агент никогда не пишет в `raw/`.
3. Задайте пути: экспортируйте переменные в каждом терминале или храните их в `.env`
   (`cp .env.example .env`, раскомментируйте `GTA_VAULT_ROOT`, затем `set -a; . ./.env; set +a`).
   Ни один инструмент не читает `.env` сам.
4. Запускайте агента в папке хранилища. Claude Code: `cd ~/my-vault`, затем `claude --add-dir ~/gta-law`
   (путь к папке, куда вы клонировали репозиторий); он читает `CLAUDE.md`, поэтому создайте `CLAUDE.md` с одной
   строкой `Read AGENTS.md first and follow it.` Codex читает `AGENTS.md` сам.
5. Установите навыки агента: [skills.md](../skills.md#installing-the-skills) (на английском).

С первого дня: не коммитьте реальные данные по делам в этот репозиторий, держите хранилище приватным и
относитесь к каждой напечатанной дате как к поводу проверить документ, а не как к окончательному ответу.
