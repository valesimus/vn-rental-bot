# report — страница результатов
- `build_html.py` — `build(ads, cfg, run_start)`: считает км до центра (core/geo.py), подставляет данные в шаблон, пишет `listings.html`
- «❓ Непонятное»: объявления без цены; ✓ (цена + место) / ✗; решения в localStorage `rent_decisions_v1`
- карта: Leaflet (cdnjs) + плитки Esri; точки трёх цветов цены; координаты — `core/geo.point` (поля la/ln)
- `template.html` — подборка «дёшево + близко» (цена + km_cost·км), карточки, фильтры (цена, км, источник, поиск, койко-места, новые, без цены), сортировка; без интернета
Зависит от `core/store.py` (формат строк), `core/geo.py`.
- `build_ru1.py` + `ru1_template.html` — сайт пользователя ru1 (карта, карточки, фото копией в site_ru1/img); `key_facts.py` — ключевое по-русски.
