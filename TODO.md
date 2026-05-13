# Inventory (computer class equipment) TODO

## Information gathered
- Текущий проект — Flask + SQLAlchemy + SQLite (app.py + шаблоны form.html/users_list.html).
- Сейчас он хранит “users”, необходимо заменить на учет оборудования/компьютеров.

## Plan
1. Обновить `app.py`: заменить модель User на модель оборудования/компьютеров.
2. Добавить маршруты:
   - POST сохранение записи оборудования
   - список оборудования
   - отчет о наличии/сводка по статусам
   - выгрузка Excel (xlsx)
3. Обновить `templates/form.html`: форма ввода инвентаря/компьютеров.
4. Обновить `templates/users_list.html`: таблица/карточки записей + ссылка/кнопки на отчет и Excel.
5. Обновить/добавить стили `static/style.css` под новый UI.
6. Добавить файл-шаблон Excel `inventory_template.xlsx`.
7. (Если нужно) Обновить `requirements.txt` добавив генерацию xlsx (openpyxl).

## Dependent files
- app.py
- templates/form.html
- templates/users_list.html
- static/style.css
- requirements.txt
- inventory_template.xlsx

## Followup steps
- pip install -r requirements.txt
- python app.py
- Проверить добавление записей, отчет и скачивание Excel.

## Status
- [x] Step 0: inventory template (CSV) created
- [x] Step 1: app.py model/routes
- [x] Step 2: templates/form.html
- [x] Step 3: templates/users_list.html
- [ ] Step 4: styles (в пределах текущего UI)
- [ ] Step 5: Excel template + export (сейчас CSV, т.к. XLSX не добавлен)
- [ ] Step 6: requirements.txt + install/test



