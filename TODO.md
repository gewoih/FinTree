- [ ] Создать страницы «Политика конфиденциальности» и «Пользовательское соглашение» и подключить к ссылкам в футере — **обязательно до запуска Яндекс.Директ** (ссылки пока ведут на `#`).

- [ ] `FT-TODO-055` Отсутствуют DB-индексы на высококардинальных полях.

- [ ] `FT-TODO-062` `RetrospectiveService`: (a) `ValidateRatings()` не сообщает какой именно рейтинг невалиден; (b) `HasMeaningfulContent()` дублируется для двух разных типов команды.
  **Fix:** Добавить значение/индекс в сообщение об ошибке; объединить дублированные методы через общий интерфейс или generic.
  **Files:** `FinTree.Application/Retrospectives/RetrospectiveService.cs` lines 193–222

- [ ] `FT-TODO-064` `EvolutionTab` still formats and models KPI values through its own `evolutionModels.ts` pipeline instead of the shared analytics formatting layer. Direct `toFixed` calls are already gone, but the tab can still drift from the dashboard display contract because formatting rules now live in two places.
  **Fix:** Consolidate `EvolutionTab` onto the shared analytics formatting contract or extract a single reusable formatting layer used by both `models.ts` and `evolutionModels.ts`.
  **Files:** `react-app/src/components/analytics/EvolutionTab.tsx`, `react-app/src/components/analytics/evolutionModels.ts`, `react-app/src/components/analytics/models.ts`

- [ ] `FT-TODO-066` `MonthlyScoreService.CalculateTotalMonthScore` возвращает `null`, если хотя бы один компонент `null`. У пользователей, которые ведут только расходы (без доходов), `savingsRate = null` → вся оценка месяца пустая, центральный виджет страницы не отображается.
  **Fix:** Деградировать мягко — считать оценку по доступным компонентам, отсутствующие помечать «нет данных», а не обнулять весь скор.
  **Files:** `FinTree.Application/Analytics/Services/Metrics/MonthlyScoreService.cs`

- [ ] `FT-TODO-067` Стабильность даёт балл 100/100 с одного дня расходов (`requiredStabilityDays = 1`, MAD одного значения = 0). В начале месяца это даёт ложные +25 пунктов к оценке месяца; флаг `isPreview` влияет только на отображение, но не на расчёт балла.
  **Fix:** Не учитывать компонент стабильности в `TotalMonthScore`, пока дней с расходами меньше ~5–7 (либо поднять `requiredStabilityDays`).
  **Files:** `FinTree.Application/Analytics/Services/DashboardService.cs`, `FinTree.Application/Analytics/Services/Metrics/StabilityService.cs`

- [ ] `FT-TODO-068` Виджет «Изменения по категориям» скрывает категории, появившиеся только в текущем месяце: при `previous (base) <= 0` строка пропускается. Самый заметный новый расход месяца не попадает ни в «Рост», ни в «Снижение».
  **Fix:** Показывать новые категории отдельной пометкой («новая»), а не отбрасывать.
  **Files:** `FinTree.Application/Analytics/Services/CategoryDeltaService.cs`

- [ ] `FT-TODO-069` `ForecastService` использует жёстко зашитые индексы перцентилей (`simTotals[3_500/6_000/8_500]`), завязанные на `BootstrapingSimulationsCount = 10_000`. При смене константы прогноз тихо сломается.
  **Fix:** Вычислять индекс перцентиля от фактической длины массива симуляций.
  **Files:** `FinTree.Application/Analytics/Services/ForecastService.cs` lines 132–134

- [ ] `FT-TODO-071` Образы собираются прямо на прод-сервере (`up -d --build`): build cache и слои забивают диск 14G и грузят 2GB RAM без swap. Логин в Docker Hub уже есть, но не используется.
  **Fix:** Собирать и пушить образы в CI (GitHub-hosted runner), на сервере только `docker compose pull && up -d`.
  **Files:** `.github/workflows/main.yml`, `compose.yaml`

- [ ] `FT-TODO-072` Нет регулярных бэкапов прод-БД (`fintree_pgdata`).
  **Fix:** Ежедневный `pg_dump` с ротацией и копией вне сервера.

- [ ] `FT-TODO-073` Контейнер certbot: образ `certbot/certbot:latest` без версии, и в него смонтирован `docker.sock`, то есть root-доступ к хосту только ради reload nginx.
  **Fix:** Закрепить версию образа. Reload делать без сокета, например периодическим `nginx -s reload` внутри контейнера nginx.
  **Files:** `deploy/certbot/Dockerfile`, `compose.yaml`

- [ ] `FT-TODO-074` Локальный build-выход `FinTree.Api/bin/Debug/net10.0/` рекурсивно содержит сам себя (`bin/Debug/net10.0/bin/Debug/...`, >100 уровней) — ломает grep/индексацию. Причина не выяснена (вероятно, glob в csproj или IDE-настройка).
  **Fix:** Найти, что копирует `bin` в output, и исключить; удалить `FinTree.Api/bin`.
  **Files:** `FinTree.Api/FinTree.Api.csproj`

- [ ] `FT-TODO-075` Общий рейтинг месяца: при сильно отрицательной норме сбережений (расходы в разы больше дохода) балл может попадать в диапазон «average» с текстом «Ситуация под контролем» — для аудитории с низкой фин. грамотностью это вводит в заблуждение. Также `TotalMonthScoreDeltaPoints` приходит `null`, хотя у предыдущего месяца есть балл → «Нет данных для сравнения».
  **Fix:** Отрицательная норма сбережений должна ограничивать балл сверху; найти, почему backend не считает delta при наличии предыдущего балла.
  **Files:** `react-app/src/components/analytics/models.ts:166-205`, backend-расчёт global score

- [ ] `FT-TODO-077` Личный инструмент `.claude/fin-advisor/finportfolio`: слабая валидация входов и погрешности на границах (по независимому ревью 16.11.2026): `fx` = 0, строковые `stated_total`/`cost`, NaN в стоимости и `--contribution`, пустой `accounts`, отрицательный `target`, `"new_money": "false"` читается как `True`; деление на ноль при `target: 0` и `tolerance_pp: 0`; доля ровно на границе допуска (0.55 при цели 0.5 и допуске 5) из-за float даёт `over` вместо `ok`; `_invest_plan` при недоступном API добавляет до ~60 с повторов к отчёту.
  **Fix:** Строгая проверка типов и диапазонов в `model.py`, округление отклонения перед сравнением в `calc.py`, один запрос ретроспективы без повторов в `_invest_plan`.
  **Files:** `.claude/fin-advisor/finportfolio/model.py`, `.claude/fin-advisor/finportfolio/calc.py`, `.claude/fin-advisor/finmetrics/__main__.py`

- [ ] `FT-TODO-080` `.claude/fin-advisor`: новые ветки без своих тестов — предел просадки (`max_drawdown`, `stress.within_limit`), сценарии просадки (`scenarios`, валидация `moves`), план `rebalance`, модель срока от трат (`fi.monthly_expenses`, `projected_salary`). Существующие 115 тестов проходят; новые не писались (тесты — только по просьбе владельца).
  **Fix:** Тесты на `stress` со `scenarios`, на валидацию `max_drawdown` и сценариев, на `rebalance_to_target` и на `months_to_fi` со сменой зарплаты по `expected_salary`.
  **Files:** `.claude/fin-advisor/tests/test_portfolio_calc.py`, `.claude/fin-advisor/tests/test_portfolio_scenarios.py`, `.claude/fin-advisor/tests/test_metrics.py`

- [ ] `FT-TODO-081` «Прогноз расходов» для прошлого месяца: линия «Базовый уровень» считается как среднее на сегодня (`nowUtc`), а не на конец выбранного месяца — при просмотре старых месяцев база «плавает» и не соответствует тому времени.
  **Fix:** Передавать в `GetAverageDailyExpenseAsync` конец выбранного месяца для прошлых месяцев.
  **Files:** `FinTree.Application/Analytics/Services/ForecastService.cs` (расчёт `baselineDailyRate`)

- [ ] `FT-TODO-082` Линия «Медианный прогноз» на деле — 60-й процентиль (`simTotals[6_000]`), коридор — P35–P85. Подпись вводит в заблуждение.
  **Fix:** Либо брать P50, либо переименовать в «Ожидаемый прогноз» и пояснить сдвиг в подсказке.
  **Files:** `FinTree.Application/Analytics/Services/ForecastService.cs`, `react-app/src/components/analytics/ForecastCard.tsx`

- [ ] `FT-TODO-083` `.claude/fin-advisor`: месячный отчёт без своих тестов — `month_totals`, `monthly_history`, `month_category_history`, `month_budget`, `build_month_report` и рендер страницы `monthpage.render` (проверка групп: дубли, не расходы, ровно одна `rest`). Существующие 96 тестов проходят; новые не писались (тесты — только по просьбе владельца).
  **Fix:** Тесты на бюджет месяца, на границы месяца и `before_rule`, на валидацию групп и экранирование текстов страницы.
  **Files:** `.claude/fin-advisor/tests/test_metrics.py`, `.claude/fin-advisor/tests/test_report.py`, новый `.claude/fin-advisor/tests/test_monthpage.py`

- [ ] `FT-TODO-084` Возвраты (`TransactionType.Refund`) оформляются только ответом в Telegram. В приложении возврат виден и удаляется, но оформить его нельзя: нет эндпоинта и кнопки «Оформить возврат» у расхода. Расходы, удалённые раньше вместо возврата, не восстанавливаются: прошлые месяцы с такими удалениями занижены.
  **Fix:** `POST /api/transaction/{id}/refund` поверх `TransactionsService.RefundAsync` и кнопка в форме расхода.
  **Files:** `FinTree.Api/Controllers/TransactionController.cs`, `FinTree.Application/Transactions/TransactionsService.cs`, `react-app/src/features/transactions/TransactionFormModal.tsx`

- [ ] `FT-TODO-085` Возвраты без тестов: правила `Account.AddRefund` и `TransactionsService.RefundAsync` (остаток, дата, частичный возврат), запрет удаления и правки покупки с возвратами, разбор `возврат 1500 05.12` / `#2` в Telegram, чистые расходы в `MonthlyAggregator`, `CashflowAverageService`, `EvolutionService` и в `.claude/fin-advisor` (`net_expense`, группы `monthpage`).
  **Fix:** Юнит-тесты на домен и разбор команд; тест дашборда с возвратом в другом месяце.
  **Files:** `FinTree.Domain/Accounts/Account.cs`, `FinTree.Application/Telegram/TelegramOperationsService.Replies.cs`, `.claude/fin-advisor/tests/test_metrics.py`

- [ ] `FT-TODO-086` Дашборд: категория, которая за месяц ушла в ноль или минус (вернули покупку прошлого месяца), в структуру расходов не попадает. Диаграмма сама по себе сходится (в центре сумма показанных категорий, доли дают 100%), но эта сумма больше итога месяца в шапке на величину такого возврата, и пояснения на экране нет.
  **Fix:** Отдавать с бэкенда сумму скрытых возвратов и показывать под диаграммой строку «Возвраты покупок прошлых месяцев: -N».
  **Files:** `FinTree.Application/Analytics/Services/CategoryItemBuilder.cs`, `react-app/src/components/analytics/SpendingPieCard.tsx`
