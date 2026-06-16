# Polaris Production Intelligence v4

This version fixes the main issues from v3:

- current stage no longer incorrectly overwrites every well as End-of-Life
- Well Tracker uses filters + pagination instead of a 5,000-row display cap
- contacts can be uploaded or edited
- equipment economics include monthly revenue, monthly unit cost, one-time unit cost, GM %, and sales cycle days
- confidence is separated into BBL/BOPD confidence, forecast confidence, economics confidence, contact confidence, and total confidence
- alerts use contact date, lead alert date, transition date, total confidence, economics, and urgency
- TAM shows risk-adjusted annual gross margin by operator
- Single Well DCA has editable decline model, Di, b, terminal decline, and forecast months
- oil and gas prices can be refreshed through yfinance when deployed with internet access
- historical tail fit is included and can be blended into Di

## Run

```bash
pip install -r requirements.txt
streamlit run streamlit_app.py
```

## Notes

Sales cycle days and unit costs are editable assumptions. They are not pulled from a public source.
Use your company pricing/costs when available.


## v4.1 fix

Fixed an AttributeError during model build when an optional water column, especially `f36_water`, is missing from the uploaded production data. Missing optional oil/gas/water columns now default to a zero-valued Series instead of a scalar.


## v4.2 fix

Fixed `StreamlitDuplicateElementId` by adding explicit unique widget keys to repeated inputs,
especially the repeated `Terminal annual decline` and `Forecast months` controls in Assumptions
and Single Well DCA.


## v4.3 fix

Fixes:
- blank DCA charts for early-life wells caused by NaN tail-fit Di values
- blank forecast table rows
- live oil/gas refresh now updates the editable assumption widgets immediately
- removed tam_formula_note from Operator TAM
- contact matching is less brittle
- Single Well DCA now plots oil, gas, water, liquid, cumulative volumes, GLR, and production revenue/cost forecast


## v4.4 update

Changes:
- Tail fit and growth forecasts are OFF by default.
- Removed contacts from total confidence weighting.
- Added editable priority score weights in Alerts.
- Added clearer tail-fit explanation.
- Single Well DCA now shows Estimated EUR, Lift Transition Points, and a forecast table.
- Added chart data expanders under charts.
- Forecast table includes rate, GLR, cumulative production, lift method, and equipment.


## v4.5 update

Changes:
- Well Tracker is sorted by current stage order and then highest current BOPD by default.
- Risk-adjusted GM, TAM, and priority now use BBL/BOPD confidence and BBL/BOPD variance, not total confidence.
- Total confidence remains as an informational diagnostic only.
- DCA controls now force b=0 for Exponential/Fallback and b=1 for Harmonic.
- Terminal decline control is disabled for methods that do not use terminal decline.
- Tail-fit input labels and explanations are clearer.
- Removed the contacts-weight text from the assumptions page.
- Added a confidence breakdown table in Single Well DCA.


## v4.6 UI refresh

Changes:
- Added polished navy/blue theme, hero header, sidebar status panel, and tab icons.
- Added clearer section cards and workflow cards.
- Styled metrics, tabs, expanders, and badges.
- Added single-well badges for current stage, recommended lift, and priority.
- Renamed major settings sections with clearer icons and descriptions.


## v4.7 Flowco UI + calculations tab

Changes:
- Added Flowco logo in the full-width header and sidebar.
- Widened the app container to use nearly the full browser width for tables.
- Added a new Calculations and Equations tab with all major formulas in one place.
- Improved sidebar with model status, price status, run checklist, and confidence notes.
- Removed emojis from expander/dropdown headers.
- Added clearer BOPD confidence explanation.
- Startup still attempts live oil/gas prices through yfinance, with manual refresh available.


## v4.8 UI and model layout cleanup

Changes:
- Removed the sidebar confidence note.
- Added real sidebar controls: build/rebuild model, refresh live prices, and clear model/data.
- Moved the upload Build/Refresh button to the top of the Upload Data tab.
- Added icons back to tabs only.
- Added BOPD sorting note to the Well Tracker pagination caption.
- Moved Selected Well full row above the DCA charts.
- Rebuilt the calculations tab with readable text formulas and explanations instead of hard-to-read rendered equations.
- Moved global DCA and historical tail settings to the Single Well DCA tab with the Basin Reference table.
- Removed DCA/tail/basin settings from the Assumptions tab.
- Replaced chart + data expander pattern with a Graph/Data toggle so each section shows either chart or table.
- Bottom expanders are closed by default.


## v4.9 UI / export / margin update

Changes:
- Added more bottom padding and fixed-height data editors to reduce bottom-page scroll glitches.
- Sidebar now says Live Prices and keeps build/rebuild, refresh prices, and clear model/data controls.
- Workflow cards now use 1, 2, 3, 4 instead of 01, 02, 03, 04.
- Sidebar updates immediately after a new upload by rerunning once after the file is loaded.
- Removed contact_confidence from calculations and alert outputs.
- Added CSV export buttons to editable tables and forecast chart source tables.
- Single-well forecast table is exportable.
- Default lift decision rule BOPD ranges are now aligned closer to stage thresholds.
- Added editable min_margin_per_bbl requirements for ESP, ESP or HPGL, HPGL, Conventional Gas Lift, Gas Lift or HPGL, and Plunger Lift.


## v5.0 color / generic production data / formatting update

Changes:
- Added more color, patterned background accents, stronger card styling, and bolder typography across the app.
- Removed visible Enverus-specific wording so the app presents as a generic production-data tool.
- Forecast table in Single Well DCA now displays through the selected DCA forecast months, default 240.
- Confidence and variance fields now display as percentages with two decimal places.
- Default visible basin/contact reference columns now use generic names like Basin and operator.
- Raw uploaded production data is exportable from the Upload Data tab.


## v5.1 Polaris / performance / contacts update

Changes:
- Renamed the app to **Polaris Production Intelligence**.
- Reduced upload-tab lag by hiding the raw spreadsheet preview by default and using a lightweight, selectable preview.
- Reduced large-table default page size from 500 to 250 rows.
- Expanded the Operator Contacts table to support common contact-list exports:
  operator/company, contact_name, first_name, last_name, title, email, phone, mobile_phone, office_phone, linkedin, owner, and notes.
- Contact upload now normalizes common spreadsheet column names and updates the Alerts table with contact name, email, phone, title, owner, and notes.


## v5.2 Well Location map update

Changes:
- Added a new **Well Location** tab after Single Well DCA.
- The map uses satellite imagery and clickable well pins when latitude/longitude are available.
- Production uploads can now auto-map latitude/longitude columns if present.
- Added optional well-location upload for files containing API/name/operator plus latitude and longitude.
- Popups include API, well name, operator, basin, stage, BOPD, lift recommendation, transition timing, confidence, risk-adjusted GM, and contact details.
- Added external drilling search links by API/name/operator for lookup support.
- Important: accurate integrated pin placement requires coordinates. API/name/operator alone cannot guarantee exact map placement without a coordinate source.


## v5.3 Contact upload encoding fix

Changes:
- Fixed `UnicodeDecodeError` when uploading Windows/Excel CSV contact exports.
- CSV upload now tries UTF-8, UTF-8-SIG, CP1252, and Latin-1 before failing.
- Contact table now recognizes and preserves columns from the attached contact file:
  First Name, Last Name, Company Name, Email, Phone Number, Contact Owner, Brand, Create Date, and Job Title.
- Alerts still receive normalized contact fields: contact name, email, phone, title, owner, and notes.


## v5.8 Restored UI + smoke-checked build

Changes:
- Rebuilt this from v5.3, the last stable UI base, instead of patching the broken v5.6/v5.7 file.
- Restored the full sidebar and original page layout.
- Restored `build_model`, `metric_row`, and the main `tabs` definition.
- Kept the contact CSV encoding fix.
- Kept the contact upload pandas mask fix.
- Kept the Well Location map tab, but patched it safely so it does not delete core app functions.
- Removed generic X/Y coordinate detection and added coordinate validation to avoid off-Africa map centering.
- Added individual well map zoom plus operator/basin/well/stage map filters.
- Added structure checks for `build_model`, `metric_row`, `tabs`, sidebar, and Well Location before packaging.

Validation:
- Python compile check passed for all `.py` files.
- Structure checks passed: {'build_model_defined': True, 'metric_row_defined': True, 'sidebar_present': True, 'tabs_defined': True, 'tabs_before_pages': True, 'well_location_present': True, 'contact_mask_fix_present': True}
- Contact upload test passed: raw 5,313 rows x 9 cols; normalized 5,313 rows x 18 cols.


## v5.9 Map note cleanup

Changes:
- Removed the blue “Map logic” line from the top of the Well Location page.
- Kept the location upload, map filters, individual-well zoom, and coordinate quality diagnostics.
- Kept all v5.8 smoke-checked structure fixes.


## v6.0 Texas RRC API → location join

Changes:
- Added Texas RRC Well Layers ZIP upload to the Well Location tab.
- The app now maps Texas API numbers to latitude/longitude by reading RRC surface well shapefiles.
- It reads only the county zips needed by the Texas APIs in the current Well Tracker, which keeps it much faster than scanning all 250 counties.
- Supports the full RRC county bundle (`documents_YYYYMMDD.zip`) or one county zip (`well###.zip`).
- Uses RRC surface well layer fields: API, LAT83, LONG83, RELIAB, SYMNUM, WELLID, and SURFACE_ID when available.
- Keeps generic API+latitude+longitude location upload as a fallback.
- Keeps the restored UI/sidebar/tabs from v5.9.

Validation:
- Python compile check passed for all `.py` files.
- Structure checks passed: {'build_model_defined': True, 'metric_row_defined': True, 'sidebar_present': True, 'tabs_defined': True, 'tabs_before_pages': True, 'well_location_present': True, 'rrc_reader_present': True, 'pyshp_requirement': True}
- RRC parser sample test passed: matched 2 sample API locations: [('4232947328', 31.97436158, -102.25940563, '329'), ('4204132542', 30.63799394, -96.51188364, '041')]

Note:
- The RRC data file is not embedded into this app zip because the full county bundle is large and may exceed GitHub/Streamlit deployment limits. Upload the RRC ZIP in the Well Location tab when needed.


## v6.1 RRC import fix

Changes:
- Fixed runtime error: `name 're' is not defined` when building the Texas RRC API location join.
- Added a clearer message if the uploaded ZIP is not the RRC Well Layers ZIP/county bundle.
- Keeps v6.0 Texas RRC API-to-location workflow.


## v6.2 Fast upload / lightweight memory mode

Changes:
- Upload tab now reads only the file header first, instead of loading the entire CSV/XLSX immediately.
- Model build reads only the mapped source columns needed for the model.
- Raw dataframe is no longer kept in memory by default.
- Preview is on-demand only with a `Load preview only` button.
- Removed automatic full raw-data table rendering/download generation during upload.
- Added original-file download from stored bytes instead of building a giant CSV from the dataframe.
- Sidebar/build buttons now work from the stored upload bytes, not only from `raw_df`.
- Keeps v6.1 RRC API-location join and contact fixes.

Validation:
- Python compile check passed for all `.py` files.
- Structure checks passed: {'build_model_defined': True, 'sidebar_present': True, 'tabs_defined': True, 'fast_upload_helpers_present': True, 'header_reader_imported': True, 'raw_df_not_required_for_build': True, 'keep_raw_default_false': True}
- Sample CSV test: header 31 cols in 0.02s; mapped subset 60,519 rows x 22 cols in 0.24s; preview 25 rows in 0.01s.
- Contact CSV test passed: 5,313 raw rows → 5,313 normalized rows.


## v6.3 Quality, scenarios, operator account, backtesting, and sales export

Changes:
- Added Data Quality tab immediately after Upload Data.
- Added Base / Conservative / Aggressive scenario selector with definitions and assumption effects.
- Added Operator Account View tab with account-level metrics, top wells, alerts, contacts, and one-click sales export.
- Added forecast backtesting using F3 to predict month-12 trailing BOPD and compare against actual F9→F12 production.
- Improved alert priority: stale negative outreach windows roll forward to the next lifecycle stage and are filtered unless the transition itself is near-term.
- Added forecast confidence notes and formula explanation.
- Added missing-water-cut assumption so liquid no longer automatically equals oil when water production data is missing.
- Added operator-specific Excel sales package with Summary, Top_Wells, Top_Alerts, Contacts, and Assumptions sheets.

Validation:
- Python compile check passed for all `.py` files.
- model smoke: wt (5000, 130), alerts (2091, 62), tam (68, 10), sales export 10560 bytes
- Structure checks: {'data_quality_tab': True, 'operator_account_tab': True, 'sales_export': True, 'scenario': True, 'backtest': True, 'tabs_list': True}


## v6.4 Speed, Alerts, Backtesting, Water Cut, and Sales Export polish

Changes:
- Replaced Streamlit tabs with sidebar page navigation so only the selected page renders. This should make editing assumptions and moving around much faster.
- Backtesting now shows median raw error, weighted error, and capped average error. This avoids one or two tiny-rate outliers making the average look absurd.
- Alerts now require a positive future contact date inside the lookahead window, or an immediate transition. 0/negative contact days no longer count as normal alerts.
- Added editable max alert lookahead days.
- Priority reasons are now short and specific instead of repeating “high economics” everywhere.
- Moved scenario comparison below BBL/BOPD confidence weights.
- Added editable water cut control in Single Well DCA. If water data exists, default uses calculated well water cut; if not, default uses the missing-water assumption.
- Removed the long water note from Data Quality.
- Sales export now has cleaner formatting, a sales playbook sheet, top wells/alerts, contacts, and a forecast comparison sheet with multiple DCA methods and a chart.
- Calculation page reordered to match app workflow and shortened.

Validation:
- Python compile check passed for all `.py` files.
- Structure checks: {'sidebar_navigation': True, 'no_streamlit_tabs': True, 'data_quality_page': True, 'single_well_water_cut_control': True, 'scenario_after_confidence': True, 'alert_lookahead_setting': True, 'compact_calculations': True}
- Pipeline smoke test passed: 5,000 wells, 252 alerts under stricter v6.4 rule, sales export 14,846 bytes.


## v6.5 Tabs, speed, alerts, and sales export cleanup

Changes:
- Restored top tab-style navigation while keeping lazy page rendering. This avoids the slow behavior of true Streamlit tabs while looking/feeling closer to tabs than the sidebar selector.
- Removed the “Current page” chip.
- Vectorized Well Tracker current-BOPD estimation, stage transition assignment, future-lift recommendation, and lift rule matching.
- Alerts now exclude End-of-Life wells at or below the editable BOPD cutoff, default 3 BOPD.
- Priority reason moved to the end of the Alerts table/export and shortened.
- Operator Account and Sales Export now sort by closest lift transition first.
- Single Well DCA water cut control clarified.
- Terminal decline is no longer greyed out.
- Single Well DCA now includes a combined model average months-to-transition section.
- Calculations page was rebuilt to be more readable but still ordered by workflow.
- Sales export removes Sales_Playbook, uses vertical assumptions, cleaner forecast labels, and a stronger summary page.
- Live price pull now has a second yfinance fallback route.

Validation:
- Python compile check passed for all `.py` files.
- Structure checks: {'top_tab_style_nav': True, 'no_current_page_chip': True, 'vectorized_build_well_tracker': True, 'vectorized_lift_recommendation': True, 'vectorized_stage_transition': True, 'low_eol_filter': True, 'sales_playbook_removed': True, 'vertical_assumptions': True, 'combined_model_avg': True, 'calc_reworked': True}
- Full sample pipeline passed: 60,519 wells, 4,179 alerts. read 0.56s, standardize 0.29s, well_tracker 26.19s, forecast/econ/alerts 8.61s, sales export 14,020 bytes.


## v6.6 Upload + progress + manual model + map cleanup

Changes:
- Production data and contacts upload are now side-by-side on the Upload Data tab.
- Build/Rebuild model now shows a progress bar and step text.
- Added a Manual Model tab for small uploaded assumption tables and quick curves/transition timing.
- Rebuilt Well Location as a simple filter + interactive map using already-modeled wells/coordinates. No RRC/location upload controls on that page.
- Fixed Single Well DCA combined model timing error by importing/guarding `months_to_threshold`.
- Sales export Summary sheet now has the header at the top and the metrics table underneath it.
- Live prices initialize automatically on app start when yfinance succeeds.
- Faster basin-reference attachment with vectorized lookup.

Validation:
- Python compile check passed.
- Structure checks: {'contacts_same_tab': True, 'progress_build': True, 'manual_model': True, 'simple_map_no_upload': True, 'months_import': True, 'summary_startrow': True, 'fast_basin': True}
- Smoke test: 2000 row smoke passed, 5 alerts; read 0.60s, standardize 0.07s, well_tracker 0.05s, forecast/econ 0.47s, sales 14056 bytes


## v6.7 Well-level backtesting

Changes:
- Removed the headline total/average/capped backtest error metrics.
- Backtesting is now well-by-well with error bands: Good, Usable, Weak, Poor.
- Shows individual BOPD error, percent error, over/under-forecast direction, and diagnosis.
- Adds filters for error band and basin/operator/well/API.
- Keeps the full exportable backtest table for calibration.


## v6.8 Manual Model, Map Cache, UI, and Cleanup

Changes:
- Manual Model now has editable single-well controls instead of requiring an upload first.
- Backtesting intro text now explains what the test actually does.
- Alert technical columns are hidden/removed from the normal displayed/exported Alert table.
- Combined model average has optional Tail Fit inclusion, off by default unless support is strong.
- Well Location now automatically uses an embedded Texas RRC API-coordinate cache when present.
- Overview and sidebar received a more dashboard/tile-style UI with hot-alert cards.
- End-of-Life alert BOPD cutoff remains editable in Alert settings.
- Optional batch upload remains available inside Manual Model.

Validation:
- Python compile check passed for all `.py` files.
- Checks: {'manual_interactive': True, 'backtest_caption_replaced': True, 'technical_columns_hidden': True, 'alerts_cols_removed': True, 'tail_optional': True, 'embedded_cache_loader': True, 'metro_tiles': True, 'cache_file_present': True}
- Embedded RRC cache built: 27,093 locations in 23.0s.


## v6.9 UI tile navigation, Flowco poster, and map explanation
- Styled workflow navigation to feel more like square/tile tabs.
- Added Flowco poster branding to hero/overview for a more modern and digestible UI.
- Added a clearer quick-start guide on Overview.
- Expanded backtesting column explanations.
- Added API-prefix/state explanation on Well Location so users can see why non-Texas wells remain unmapped under the current built-in cache.


## v7.0 Public API Map

Changes:
- Map page can now live-query missing filtered New Mexico and North Dakota API coordinates using public ArcGIS services.
- Texas still uses the packaged RRC coordinate cache.
- Map page now shows source coverage by API prefix/state and mapped count.
- Added a visible note explaining `error_bopd` and `abs_error_bopd`.
- Added requests dependency for public GIS lookup.


## v7.1 UI, Calculations, Manual Model, and Sales Export Fix

Changes:
- Restored Flowco logo to the top-right hero area and removed the Built for the Journey poster/note from the main UI.
- Replaced sidebar logo with the uploaded Flowco F mark.
- Reordered tabs so Calculations is last.
- Removed overview workflow cards and moved the important notes/equations into the Calculations tab.
- Rebuilt Calculations as an equation audit page with actual model equations.
- Fixed Manual Model so entering production rate runs the curve/transition outputs without the previous NameError.
- Improved main section tabs to be more colorful tile-style navigation.
- Fixed selected-operator Sales Export by generating from the full model filtered by the selected operator and adding preview metrics.


## v7.2 UI and Map Fix

Changes:
- Sidebar now uses the exact Flowco F logo uploaded in the latest request.
- Main top-right logo is smaller.
- Top navigation is compact again.
- Overview now has a grid of visual page cards plus the Built for the Journey image with no caption.
- Removed the Streamlit DeltaGenerator/code-wall issue on the Well Location page.
- Public location lookup now checks the first supported missing NM/ND APIs even when no filter is applied.
- Added an approximate basin/operator map fallback when exact coordinates are still missing, so the map page is no longer just a blank table.
- Removed visible mentions of generative AI assistant names from code/site text.


## v7.3 Overview, Sidebar Logo, and Map Coordinate Fix

Changes:
- Sidebar logo now uses a transparent-background version of the uploaded Flowco F icon.
- Top navigation tabs are smaller and flatter again.
- Overview no longer shows the extra Overview section header/module.
- Quick start is highlighted at the top of the Overview page.
- Overview layout is simplified to grid cards on the left and Built for the Journey on the right.
- Grid cards are smaller.
- Exact map matching now treats placeholder 0/0 coordinates as missing, so API/RRC cache coordinates can fill correctly.
- Kept code-wall fix on the Well Location page.


## v7.4 Polaris overview, map error fix, and homepage actions

Changes:
- Renamed visible app title to Polaris Production Intelligence.
- Rebuilt Quick Start into a more visual five-step workflow.
- Added production/contact upload controls directly on the Overview page.
- Added selected-operator sales package export directly on the Overview page.
- Made the Overview grid cards clickable through URL section links.
- Made the grid cards slightly narrower/smaller.
- Built for the Journey image now uses full-image contain layout so the full picture fits better.
- Fixed Well Location TypeError from incorrect coordinate validation keyword names.


## v7.5 Compact Overview and Navigation Fix

Changes:
- Shrunk Overview grid cards and Built for the Journey image to better fit on one screen.
- Removed the empty-looking white bar under Quick Start by moving upload/export controls into a compact expander.
- Made Quick Start more visually involved with compact step cards.
- Set Overview grid links to target the same browser tab.
- Set the Well Location public API lookup checkbox to be unchecked by default.


## v7.6 Overview fit and tab behavior

Changes:
- Shrunk the Overview grid cards and Built for the Journey image so they fit better on one page.
- Removed the Quick Start subtitle text.
- Made Quick Start more visual without the extra blank space.
- Removed the Calculations purpose banner.
- Changed colored Overview grid tiles to click the existing top navigation instead of using URL section links.
- Made top navigation tabs navy blue and smaller.
- Added more top padding so the title does not get hidden by the Streamlit toolbar.


## v7.7 Overview clickable cards and sidebar color

Changes:
- Sidebar background is now dark/black/navy.
- Quick Start step cards now use navy backgrounds instead of white.
- Overview grid cards are now real Streamlit buttons, so they switch tabs inside the current session instead of using browser links or JavaScript.
- Built for the Journey is shown as a normal full image in a narrow right column so the full picture displays without weird cropping.


## v7.8 Polished UI

Changes:
- Reverted sidebar to a readable light theme.
- Added a navy main app background with white cards for readability.
- Added colored top navigation tabs.
- Made Overview buttons visually stronger and actually usable.
- Kept the Built for the Journey image as a full image, not a cropped background.
- Added final CSS polish after running a local syntax check.


## v7.9 Blue Overview Cleanup

Changes:
- Removed the colored grid navigation cards from Overview.
- Added a stronger navy/blue main app background.
- Added a Polaris command center next to Built for the Journey to fill the whitespace with useful model status and next-action buttons.
- Kept sidebar light/readable.
- Improved contrast for labels like Main sections so text is easier to read.


## v8.0 Expanded Command Center

Changes:
- Expanded the Overview Command Center into a true status dashboard.
- Shows recommended next action based on whether data, contacts, and alerts are loaded.
- Shows wells modeled, active alerts, risk-adjusted TAM, mapped wells, top alert operator, average current BOPD, and average confidence.
- Added direct next-action buttons for Upload, Quality, Alerts, and Export.


## v8.1 Readability and Color Fix

Changes:
- Fixed hard-to-read navy/gray text on the navy background by making page labels white and card text dark.
- Rebuilt the Overview Command Center so it no longer creates a blank white box.
- Gave every top navigation tab its own color instead of repeating navy after Alerts.
- Made Build/Refresh and other primary buttons orange instead of navy.
- Kept white cards readable against the blue background.


## v8.2 Readability and Stable Button Pass

Changes:
- Fixed remaining black/navy text on navy backgrounds by forcing dark-page labels to white.
- Kept text dark only inside white cards, tables, expanders, alerts, inputs, and metric cards.
- Fixed the Command Center navy recommendation bar text.
- Made help/info bars light with dark text instead of navy-on-navy.
- Made all standard app buttons orange by default and orange on hover so they no longer appear white until hovered.
- Strengthened top tab color overrides so tabs after Alerts are not repeated navy.
- Fixed hero subtitle/chip contrast.


## v8.3 Final Text Contrast Fix

Changes:
- Fixed white-on-white text in dropdowns, select boxes, number inputs, text inputs, and expander headers.
- Fixed the Polaris header subtitle under the title so it stays dark on the light header card.
- Fixed help/info bars so they render as light green cards with dark text.
- Buttons now remain orange on normal, hover, focus, and active states.
- Disabled buttons are gray but readable.


## v8.4 Strong Contrast Fix

Changes:
- Added a final high-priority CSS override to force black text inside light dropdowns, fill-in fields, expanders, tables, cards, and header card.
- Header subtitle below Polaris title is forced dark.
- Expander headers and labels are forced dark when the expander background is light.
- Top navigation tab text stays white.
- Quick-start step cards and command recommendation bar stay white text because those cards are dark.


## v8.5 Navigation and Dropdown Contrast Fix

Changes:
- Fixed Overview bottom action buttons by using pending navigation instead of mutating the active radio widget key.
- Added a stronger BaseWeb/Streamlit dropdown and form contrast patch.
- Select boxes, dropdown menus, input boxes, placeholders, and widget labels now force dark text on white controls.
- Header subtitle under Polaris is forced dark with both CSS and inline fallback.


## v8.6 CSS Reset and Contrast Fix

Changes:
- Removed the conflicting v8.1-v8.5 CSS overrides instead of stacking another patch.
- Removed the broad rules that forced all main page labels/markdown to white.
- Added one cleaner contrast system:
  - light cards/dropdowns/expanders use dark text
  - dark background sections use white text
  - top tabs stay white
  - inputs/selects/dropdowns are white with black text
- Kept the bottom action buttons fixed with pending navigation.


## v8.7 Navy Text Fix

Changes:
- Made metric-card text white where metric cards sit directly on the navy background.
- Made the Polaris Command Center title and Next actions label white.
- Made the command-center status/action strip readable on the navy background.
- Kept dropdowns, inputs, tables, expanders, and light cards dark text.


## v8.8 Scoped Text Fix

Changes:
- Removed the broad rule that turned all main-page markdown/captions white.
- Added targeted `.navy-text` and custom dark-section rules so only navy-zone text becomes white.
- Kept dropdowns, inputs, expanders, tables, help bars, and light cards as dark text on light backgrounds.
- Added direct header subtitle dark-text fallback.


## v8.9 Scoped Widget Label Fix

Changes:
- Top-level labels for checkboxes, dropdowns, filters, and sales/export selectors are now white on navy.
- The actual dropdown/input values stay black on white.
- Labels inside light expanders/cards stay dark.
- Progress/status text on navy is forced white.
- Single-well EUR and lift transition point text are forced white.
- Added notes before operator-account and sales-export selectors so users know to pick an operator.
- Strengthened top tab color rules so each tab has a distinct color.


## v9.0 Light Accent Iteration

Changes:
- Replaced the color-heavy v8 UI with a cleaner light-accent theme closer to the earlier v6-style layout.
- Made production upload vs contact upload clearer with side-by-side guidance and clearer uploader labels.
- Added a Well Location checkbox to show alert wells only.
- Changed the Well Location operator filter from typed text to a selectable operator list.
- Added per-stage / per-equipment TAM in Single Well DCA using Product Economics and the selected well's confidence/variance.
- Added a sales package preview under Export before download.


## v9.2 Model, Map, and Arps Updates

Changes:
- Default decline model changed to Hyperbolic.
- Default b exponent changed to 0.70.
- Renamed Auto Smart Arps to Auto Arps.
- Combined model average now includes Hyperbolic explicitly.
- Per-stage / per-equipment TAM moved below the Single Well forecast table.
- Well Location can now use approximate basin/state placement for wells without exact coordinates so non-Texas wells are visible on the map.
- Calculations page explains Exponential, Hyperbolic Arps, Modified Arps, Auto Arps, and the b-factor bounds.


## v9.3 Decision Features

Added:
- Backtest-calibrated settings by basin/operator.
- Optional P10 / P50 / P90 forecast band in Single Well DCA.
- "Why this well?" explanation and confidence breakdown.
- Operator opportunity clusters and account call sheet.
- Map opportunity layers, including Alerts only, high-confidence, high-margin, ESP, HPGL, Gas Lift, and Plunger Lift.
- Data repair suggestions and red/yellow/green data-quality alerts.
- Product-specific TAM view.
- Recommended forecast method for each well.
- Calculations page updates for Arps, Auto Arps, forecast bands, calibration, product TAM, and clusters.


## v9.4

- Removed the large Single Well DCA “Why this well / Recommended forecast method / Confidence breakdown” bubble.
- Kept the underlying decision features from v9.3 for tables, exports, filters, and calculations.
