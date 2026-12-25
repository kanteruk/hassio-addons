## Доповнення крутить FastAPI сервер, до якого HomeAssistant звертається по URL: http://localhost:8010 (порт налаштовується)
## Токен доступу
Необов'язковий, але рекомендований. Задайте довгий випадковий рядок у налаштуваннях доповнення (поле **token**), і всі запити потребуватимуть цей токен.
Якщо поле порожнє, перевірки немає: доповненням може користуватися будь-хто у вашій мережі, а рядки `headers` у прикладах нижче не потрібні.
Токен передається в заголовку `Authorization: <токен>` (варіант `Bearer <токен>` теж працює). У secrets.yaml:
```
rf_addon_auth: "ВАШ_ТОКЕН"
```

## Список підтримуваних ендпоінтів:

### 1) Ендпоінт **/rf_toe** - Графік погодинних відключень (ГПВ) від Тернопіль-обленерго з офіційного сайту [https://toe.com.ua](https://www.toe.com.ua/)
приклад видає ГПВ, по заданих параметрах: http://localhost:8010/rf_toe?group=1.2&cityId=1111&streetId=11111&buildingNames=1а
Приклад як використовую, додаю в configuration.yaml:
```
rest:
  - resource: http://localhost:8010/rf_toe?group=1.2&cityId=1111&streetId=11111&buildingNames=1а
    headers:
      Authorization: !secret rf_addon_auth
    scan_interval: 300
    timeout: 65
    sensor:
      - unique_id: toe_gpv_1_2
        name: toe_gpv_1_2
        value_template: >
          {% set v = value_json.ranges %}
          {% if v is not none %}
            {{ v }}
          {% elif this.state | default('unknown') not in ['unknown', 'unavailable'] %}
            {{ this.state }}
          {% else %}
            немає графіка
          {% endif %}
        availability: >
          {{ value_json is not none
             and value_json.status == 'ok' }}
        json_attributes:
          - status
          - group
          - date_create
          - date_graph
          - times_off
          - times_count
          - ranges
          - ranges_tomorrow
          - tomorrow_create
```
`timeout: 65` потрібен, бо доповнення чекає відповіді API до 60 секунд, а HomeAssistant типово лише 10.

Що показує сенсор:

| Ситуація | Відповідь `/rf_toe` | Стан сенсора |
|---|---|---|
| Є відключення | `status: "ok"`, `ranges` зі списком | список діапазонів |
| Відключень немає | `status: "ok"`, `ranges: []` | `[]` |
| Графіка немає | `status: "ok"`, `ranges: null` | попередній стан, а якщо його немає - `немає графіка` |
| API не працює | `status: "500"` | `unavailable` |
| API повернув порожню відповідь | `"data empty"` | `unavailable` |
| Хибний токен або доповнення не відповідає | помилка 401 або нічого | `unavailable` |

Якщо API не працює, код відповіді все одно 200, тому перевіряйте поле `status`.

### 2) Ендпоінт **.fetch** - Парсинг динамічних веб сторінок
приклад http://localhost:8010/fetch?url=url.for.load&selector=.class1
```
scrape:
  - resource: http://localhost:8010/fetch?url=https://example.com&selector=.class1
    headers:
      Authorization: !secret rf_addon_auth
    sensor:
      - name: example
        select: "div"
```

