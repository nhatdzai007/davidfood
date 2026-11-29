# Kiểm thử thực tế

Chạy lúc: 2026-11-29T23:34:11.520912. Python 3.12.0, Django 5.2.18, MySQL 8.0.44.

Đã thực thi 557 test; 556 PASS; 0 lỗi/thất bại.

Mỗi test dùng database `test_foodiehome_db` riêng. Tiền điều kiện được tạo bởi `tests/base.py`; không dùng SQLite.

Bước chạy: `.venv\Scripts\python.exe scripts\run_tests.py`. Mục tiêu và các bước chi tiết được thể hiện bởi tên test và mã nguồn tương ứng.

| Mã | Tên test / mục tiêu | Kết quả thực tế | Trạng thái |
|---|---|---|---|
| TC-001 | `tests.test_accounts.AccountTests.test_address_delete_idor_rejected` — address delete idor rejected | Đúng kết quả assertions | PASS |
| TC-002 | `tests.test_accounts.AccountTests.test_address_idor_rejected` — address idor rejected | Đúng kết quả assertions | PASS |
| TC-003 | `tests.test_accounts.AccountTests.test_admin_approval_enables_partner` — admin approval enables partner | Đúng kết quả assertions | PASS |
| TC-004 | `tests.test_accounts.AccountTests.test_bad_email_rejected` — bad email rejected | Đúng kết quả assertions | PASS |
| TC-005 | `tests.test_accounts.AccountTests.test_bad_phone_rejected` — bad phone rejected | Đúng kết quả assertions | PASS |
| TC-006 | `tests.test_accounts.AccountTests.test_csrf_required_for_approval` — csrf required for approval | Đúng kết quả assertions | PASS |
| TC-007 | `tests.test_accounts.AccountTests.test_csrf_required_for_cart` — csrf required for cart | Đúng kết quả assertions | PASS |
| TC-008 | `tests.test_accounts.AccountTests.test_customer_cannot_approve_partner` — customer cannot approve partner | Đúng kết quả assertions | PASS |
| TC-009 | `tests.test_accounts.AccountTests.test_customer_registration_creates_preferences` — customer registration creates preferences | Đúng kết quả assertions | PASS |
| TC-010 | `tests.test_accounts.AccountTests.test_disabled_login_rejected` — disabled login rejected | Đúng kết quả assertions | PASS |
| TC-011 | `tests.test_accounts.AccountTests.test_disabled_login_wrong_password_stays_generic` — disabled login wrong password stays generic | Đúng kết quả assertions | PASS |
| TC-012 | `tests.test_accounts.AccountTests.test_duplicate_email_rejected` — duplicate email rejected | Đúng kết quả assertions | PASS |
| TC-013 | `tests.test_accounts.AccountTests.test_duplicate_phone_rejected` — duplicate phone rejected | Đúng kết quả assertions | PASS |
| TC-014 | `tests.test_accounts.AccountTests.test_email_login` — email login | Đúng kết quả assertions | PASS |
| TC-015 | `tests.test_accounts.AccountTests.test_email_login_case_insensitive` — email login case insensitive | Đúng kết quả assertions | PASS |
| TC-016 | `tests.test_accounts.AccountTests.test_invalid_approval_decision` — invalid approval decision | Đúng kết quả assertions | PASS |
| TC-017 | `tests.test_accounts.AccountTests.test_login_logout_http` — login logout http | Đúng kết quả assertions | PASS |
| TC-018 | `tests.test_accounts.AccountTests.test_logout_get_not_allowed` — logout get not allowed | Đúng kết quả assertions | PASS |
| TC-019 | `tests.test_accounts.AccountTests.test_partner_registration_pending` — partner registration pending | Đúng kết quả assertions | PASS |
| TC-020 | `tests.test_accounts.AccountTests.test_password_is_hashed` — password is hashed | Đúng kết quả assertions | PASS |
| TC-021 | `tests.test_accounts.AccountTests.test_password_mismatch_rejected` — password mismatch rejected | Đúng kết quả assertions | PASS |
| TC-022 | `tests.test_accounts.AccountTests.test_password_reset_emits_local_mail` — password reset emits local mail | Đúng kết quả assertions | PASS |
| TC-023 | `tests.test_accounts.AccountTests.test_preferences_budget_positive` — preferences budget positive | Đúng kết quả assertions | PASS |
| TC-024 | `tests.test_accounts.AccountTests.test_profile_cannot_change_role` — profile cannot change role | Đúng kết quả assertions | PASS |
| TC-025 | `tests.test_accounts.AccountTests.test_registration_cannot_grant_admin` — registration cannot grant admin | Đúng kết quả assertions | PASS |
| TC-026 | `tests.test_accounts.AccountTests.test_short_password_rejected` — short password rejected | Đúng kết quả assertions | PASS |
| TC-027 | `tests.test_accounts.AccountTests.test_unknown_email_rejected` — unknown email rejected | Đúng kết quả assertions | PASS |
| TC-028 | `tests.test_accounts.AccountTests.test_wrong_password_rejected` — wrong password rejected | Đúng kết quả assertions | PASS |
| TC-029 | `tests.test_advanced_features.AdminChartTests.test_admin_dashboard_has_monthly_customer_and_top_restaurant_charts` — admin dashboard has monthly customer and top restaurant charts | Đúng kết quả assertions | PASS |
| TC-030 | `tests.test_advanced_features.AdminChartTests.test_cancelled_orders_are_not_revenue` — cancelled orders are not revenue | Đúng kết quả assertions | PASS |
| TC-031 | `tests.test_advanced_features.ChefCalendarTests.test_cannot_move_another_chefs_day_off` — cannot move another chefs day off | Đúng kết quả assertions | PASS |
| TC-032 | `tests.test_advanced_features.ChefCalendarTests.test_drop_token_adds_day_off_and_keeps_month` — drop token adds day off and keeps month | Đúng kết quả assertions | PASS |
| TC-033 | `tests.test_advanced_features.ChefCalendarTests.test_invalid_month_falls_back_to_current` — invalid month falls back to current | Đúng kết quả assertions | PASS |
| TC-034 | `tests.test_advanced_features.ChefCalendarTests.test_month_grid_shows_bookings_and_days_off` — month grid shows bookings and days off | Đúng kết quả assertions | PASS |
| TC-035 | `tests.test_advanced_features.ChefCalendarTests.test_move_day_off` — move day off | Đúng kết quả assertions | PASS |
| TC-036 | `tests.test_advanced_features.ChefCalendarTests.test_move_rejects_past_booked_and_duplicate_dates` — move rejects past booked and duplicate dates | Đúng kết quả assertions | PASS |
| TC-037 | `tests.test_advanced_features.ChefCalendarTests.test_move_requires_post_and_chef_role` — move requires post and chef role | Đúng kết quả assertions | PASS |
| TC-038 | `tests.test_advanced_features.ChefFilterTests.test_filters_survive_pagination_links` — filters survive pagination links | Đúng kết quả assertions | PASS |
| TC-039 | `tests.test_advanced_features.ChefFilterTests.test_free_on_date_excludes_day_off_booked_and_non_working_chefs` — free on date excludes day off booked and non working chefs | Đúng kết quả assertions | PASS |
| TC-040 | `tests.test_advanced_features.ChefFilterTests.test_past_or_invalid_date_is_ignored` — past or invalid date is ignored | Đúng kết quả assertions | PASS |
| TC-041 | `tests.test_advanced_features.ChefFilterTests.test_sorting_and_rating_filter` — sorting and rating filter | Đúng kết quả assertions | PASS |
| TC-042 | `tests.test_advanced_features.DatabaseHistoryStoreTests.test_history_is_persisted_trimmed_and_hashed` — history is persisted trimmed and hashed | Đúng kết quả assertions | PASS |
| TC-043 | `tests.test_advanced_features.DatabaseHistoryStoreTests.test_old_sessions_are_purged` — old sessions are purged | Đúng kết quả assertions | PASS |
| TC-044 | `tests.test_advanced_features.RestaurantFilterTests.test_cuisine_and_name_sort` — cuisine and name sort | Đúng kết quả assertions | PASS |
| TC-045 | `tests.test_advanced_features.RestaurantFilterTests.test_min_rating_without_reviews` — min rating without reviews | Đúng kết quả assertions | PASS |
| TC-046 | `tests.test_advanced_features.RestaurantFilterTests.test_open_now_hides_closed_or_paused_restaurants` — open now hides closed or paused restaurants | Đúng kết quả assertions | PASS |
| TC-047 | `tests.test_app_download.AppDownloadPageTests.test_apk_download` — apk download | Đúng kết quả assertions | PASS |
| TC-048 | `tests.test_app_download.AppDownloadPageTests.test_apk_missing_is_404` — apk missing is 404 | Đúng kết quả assertions | PASS |
| TC-049 | `tests.test_app_download.AppDownloadPageTests.test_footer_links_app_page` — footer links app page | Đúng kết quả assertions | PASS |
| TC-050 | `tests.test_app_download.AppDownloadPageTests.test_inside_app_page_says_so` — inside app page says so | Đúng kết quả assertions | PASS |
| TC-051 | `tests.test_app_download.AppDownloadPageTests.test_local_address_warns_phone_cannot_reach_it` — local address warns phone cannot reach it | Đúng kết quả assertions | PASS |
| TC-052 | `tests.test_app_download.AppDownloadPageTests.test_page_links_app_to_the_server_it_was_opened_on` — page links app to the server it was opened on | Đúng kết quả assertions | PASS |
| TC-053 | `tests.test_app_download.AppDownloadPageTests.test_page_without_apk_explains_how_to_build` — page without apk explains how to build | Đúng kết quả assertions | PASS |
| TC-054 | `tests.test_chat.AIChatTests.test_bad_request_resets_context_instead_of_failing_forever` — bad request resets context instead of failing forever | Đúng kết quả assertions | PASS |
| TC-055 | `tests.test_chat.AIChatTests.test_changed_prompt_starts_a_fresh_model_context` — changed prompt starts a fresh model context | Đúng kết quả assertions | PASS |
| TC-056 | `tests.test_chat.AIChatTests.test_concurrent_turn_is_not_merged` — concurrent turn is not merged | Đúng kết quả assertions | PASS |
| TC-057 | `tests.test_chat.AIChatTests.test_daily_limit_enforced` — daily limit enforced | Đúng kết quả assertions | PASS |
| TC-058 | `tests.test_chat.AIChatTests.test_history_is_append_only_across_turns` — history is append only across turns | Đúng kết quả assertions | PASS |
| TC-059 | `tests.test_chat.AIChatTests.test_last_step_is_steered_by_text_not_tool_choice` — last step is steered by text not tool choice | Đúng kết quả assertions | PASS |
| TC-060 | `tests.test_chat.AIChatTests.test_no_fallback_param_for_models_without_it` — no fallback param for models without it | Đúng kết quả assertions | PASS |
| TC-061 | `tests.test_chat.AIChatTests.test_propose_add_to_cart_only_shows_a_button` — propose add to cart only shows a button | Đúng kết quả assertions | PASS |
| TC-062 | `tests.test_chat.AIChatTests.test_refusal_and_empty_answers_are_not_saved` — refusal and empty answers are not saved | Đúng kết quả assertions | PASS |
| TC-063 | `tests.test_chat.AIChatTests.test_tool_roundtrip_streams_answer_and_persists_history` — tool roundtrip streams answer and persists history | Đúng kết quả assertions | PASS |
| TC-064 | `tests.test_chat.AIChatTests.test_unparseable_tool_json_is_retried_then_gives_up_without_saving` — unparseable tool json is retried then gives up without saving | Đúng kết quả assertions | PASS |
| TC-065 | `tests.test_chat.AIChatTests.test_unsigned_thinking_block_is_never_stored` — unsigned thinking block is never stored | Đúng kết quả assertions | PASS |
| TC-066 | `tests.test_chat.AIChatTests.test_usage_counts_fallback_iterations_and_aborted_steps` — usage counts fallback iterations and aborted steps | Đúng kết quả assertions | PASS |
| TC-067 | `tests.test_chat.ChatSecurityTests.test_add_cart_json_branch_for_the_chat` — add cart json branch for the chat | Đúng kết quả assertions | PASS |
| TC-068 | `tests.test_chat.ChatSecurityTests.test_conversation_belongs_to_one_account` — conversation belongs to one account | Đúng kết quả assertions | PASS |
| TC-069 | `tests.test_chat.ChatSecurityTests.test_guest_chat_is_not_handed_to_the_next_login` — guest chat is not handed to the next login | Đúng kết quả assertions | PASS |
| TC-070 | `tests.test_chat.ChatSecurityTests.test_guest_limit_is_per_ip_not_per_session` — guest limit is per ip not per session | Đúng kết quả assertions | PASS |
| TC-071 | `tests.test_chat.ChatSecurityTests.test_history_does_not_create_sessions` — history does not create sessions | Đúng kết quả assertions | PASS |
| TC-072 | `tests.test_chat.ChatSecurityTests.test_turn_limit` — turn limit | Đúng kết quả assertions | PASS |
| TC-073 | `tests.test_chat.ChatSecurityTests.test_validation_and_limits` — validation and limits | Đúng kết quả assertions | PASS |
| TC-074 | `tests.test_chat.ChatSecurityTests.test_widget_rendered` — widget rendered | Đúng kết quả assertions | PASS |
| TC-075 | `tests.test_chat.ChatToolTests.test_input_validation` — input validation | Đúng kết quả assertions | PASS |
| TC-076 | `tests.test_chat.ChatToolTests.test_private_tools_need_login_and_only_show_own_orders` — private tools need login and only show own orders | Đúng kết quả assertions | PASS |
| TC-077 | `tests.test_chat.ChatToolTests.test_recommend_meal_uses_children_portions` — recommend meal uses children portions | Đúng kết quả assertions | PASS |
| TC-078 | `tests.test_chat.ChatToolTests.test_search_returns_only_sellable_dishes_with_links` — search returns only sellable dishes with links | Đúng kết quả assertions | PASS |
| TC-079 | `tests.test_chat.ChatToolTests.test_store_info_and_chef_tools` — store info and chef tools | Đúng kết quả assertions | PASS |
| TC-080 | `tests.test_chat.ChatToolTests.test_unavailable_dish_cannot_be_proposed` — unavailable dish cannot be proposed | Đúng kết quả assertions | PASS |
| TC-081 | `tests.test_chat.FallbackEchoTests.test_internal_blocks_before_last_fallback_are_dropped` — internal blocks before last fallback are dropped | Đúng kết quả assertions | PASS |
| TC-082 | `tests.test_chat.FallbackEchoTests.test_no_fallback_keeps_everything` — no fallback keeps everything | Đúng kết quả assertions | PASS |
| TC-083 | `tests.test_chat.FreeModeTests.test_allergen_question` — allergen question | Đúng kết quả assertions | PASS |
| TC-084 | `tests.test_chat.FreeModeTests.test_answers_without_any_api_call` — answers without any api call | Đúng kết quả assertions | PASS |
| TC-085 | `tests.test_chat.FreeModeTests.test_browser_gps_is_used_for_nearby_places_but_not_stored` — browser gps is used for nearby places but not stored | Đúng kết quả assertions | PASS |
| TC-086 | `tests.test_chat.FreeModeTests.test_invalid_location_is_ignored` — invalid location is ignored | Đúng kết quả assertions | PASS |
| TC-087 | `tests.test_chat.FreeModeTests.test_nearby_answer_comes_with_a_mini_map` — nearby answer comes with a mini map | Đúng kết quả assertions | PASS |
| TC-088 | `tests.test_chat.FreeModeTests.test_order_a_dish_shows_button_only` — order a dish shows button only | Đúng kết quả assertions | PASS |
| TC-089 | `tests.test_chat.FreeModeTests.test_order_lookup_and_promotions` — order lookup and promotions | Đúng kết quả assertions | PASS |
| TC-090 | `tests.test_chat.FreeModeTests.test_orders_need_login` — orders need login | Đúng kết quả assertions | PASS |
| TC-091 | `tests.test_chat.FreeModeTests.test_parsers` — parsers | Đúng kết quả assertions | PASS |
| TC-092 | `tests.test_chat.FreeModeTests.test_people_and_budget_use_recommendation_with_children` — people and budget use recommendation with children | Đúng kết quả assertions | PASS |
| TC-093 | `tests.test_chat.FreeModeTests.test_unknown_question_gets_menu` — unknown question gets menu | Đúng kết quả assertions | PASS |
| TC-094 | `tests.test_chat.FreeModeTests.test_vegetarian_and_price_filters` — vegetarian and price filters | Đúng kết quả assertions | PASS |
| TC-095 | `tests.test_commerce.CartCheckoutTests.test_add_cart_persisted` — add cart persisted | Đúng kết quả assertions | PASS |
| TC-096 | `tests.test_commerce.CartCheckoutTests.test_cart_options_price` — cart options price | Đúng kết quả assertions | PASS |
| TC-097 | `tests.test_commerce.CartCheckoutTests.test_cart_subtotal` — cart subtotal | Đúng kết quả assertions | PASS |
| TC-098 | `tests.test_commerce.CartCheckoutTests.test_checkout_creates_snapshots_and_clears_cart` — checkout creates snapshots and clears cart | Đúng kết quả assertions | PASS |
| TC-099 | `tests.test_commerce.CartCheckoutTests.test_checkout_deducts_stock` — checkout deducts stock | Đúng kết quả assertions | PASS |
| TC-100 | `tests.test_commerce.CartCheckoutTests.test_checkout_empty_rejected` — checkout empty rejected | Đúng kết quả assertions | PASS |
| TC-101 | `tests.test_commerce.CartCheckoutTests.test_checkout_foreign_address_rejected` — checkout foreign address rejected | Đúng kết quả assertions | PASS |
| TC-102 | `tests.test_commerce.CartCheckoutTests.test_checkout_foreign_token_denied` — checkout foreign token denied | Đúng kết quả assertions | PASS |
| TC-103 | `tests.test_commerce.CartCheckoutTests.test_checkout_idempotent_token` — checkout idempotent token | Đúng kết quả assertions | PASS |
| TC-104 | `tests.test_commerce.CartCheckoutTests.test_checkout_options_snapshot` — checkout options snapshot | Đúng kết quả assertions | PASS |
| TC-105 | `tests.test_commerce.CartCheckoutTests.test_checkout_radius_enforced` — checkout radius enforced | Đúng kết quả assertions | PASS |
| TC-106 | `tests.test_commerce.CartCheckoutTests.test_checkout_reprices_server_side` — checkout reprices server side | Đúng kết quả assertions | PASS |
| TC-107 | `tests.test_commerce.CartCheckoutTests.test_checkout_stock_rechecked` — checkout stock rechecked | Đúng kết quả assertions | PASS |
| TC-108 | `tests.test_commerce.CartCheckoutTests.test_checkout_unavailable_option_rechecked` — checkout unavailable option rechecked | Đúng kết quả assertions | PASS |
| TC-109 | `tests.test_commerce.CartCheckoutTests.test_closed_restaurant_rejected` — closed restaurant rejected | Đúng kết quả assertions | PASS |
| TC-110 | `tests.test_commerce.CartCheckoutTests.test_delete_cart_item` — delete cart item | Đúng kết quả assertions | PASS |
| TC-111 | `tests.test_commerce.CartCheckoutTests.test_distinct_options_separate_items` — distinct options separate items | Đúng kết quả assertions | PASS |
| TC-112 | `tests.test_commerce.CartCheckoutTests.test_excess_quantity_rejected` — excess quantity rejected | Đúng kết quả assertions | PASS |
| TC-113 | `tests.test_commerce.CartCheckoutTests.test_foreign_option_rejected` — foreign option rejected | Đúng kết quả assertions | PASS |
| TC-114 | `tests.test_commerce.CartCheckoutTests.test_negative_quantity_rejected` — negative quantity rejected | Đúng kết quả assertions | PASS |
| TC-115 | `tests.test_commerce.CartCheckoutTests.test_old_order_snapshot_unchanged` — old order snapshot unchanged | Đúng kết quả assertions | PASS |
| TC-116 | `tests.test_commerce.CartCheckoutTests.test_other_restaurant_replace` — other restaurant replace | Đúng kết quả assertions | PASS |
| TC-117 | `tests.test_commerce.CartCheckoutTests.test_other_restaurant_requires_confirmation` — other restaurant requires confirmation | Đúng kết quả assertions | PASS |
| TC-118 | `tests.test_commerce.CartCheckoutTests.test_same_cart_item_merges` — same cart item merges | Đúng kết quả assertions | PASS |
| TC-119 | `tests.test_commerce.CartCheckoutTests.test_sold_out_rejected` — sold out rejected | Đúng kết quả assertions | PASS |
| TC-120 | `tests.test_commerce.CartCheckoutTests.test_unapproved_restaurant_rejected` — unapproved restaurant rejected | Đúng kết quả assertions | PASS |
| TC-121 | `tests.test_commerce.CartCheckoutTests.test_unavailable_dish_rejected` — unavailable dish rejected | Đúng kết quả assertions | PASS |
| TC-122 | `tests.test_commerce.CartCheckoutTests.test_unknown_payment_method_rejected` — unknown payment method rejected | Đúng kết quả assertions | PASS |
| TC-123 | `tests.test_commerce.CartCheckoutTests.test_update_quantity` — update quantity | Đúng kết quả assertions | PASS |
| TC-124 | `tests.test_commerce.CartCheckoutTests.test_zero_quantity_rejected` — zero quantity rejected | Đúng kết quả assertions | PASS |
| TC-125 | `tests.test_commerce.CheckoutQuoteTests.test_checkout_page_shows_total_and_qr` — checkout page shows total and qr | Đúng kết quả assertions | PASS |
| TC-126 | `tests.test_commerce.CheckoutQuoteTests.test_qr_amount_and_memo_match_placed_order` — qr amount and memo match placed order | Đúng kết quả assertions | PASS |
| TC-127 | `tests.test_commerce.CheckoutQuoteTests.test_qr_only_for_bank_transfer_with_address` — qr only for bank transfer with address | Đúng kết quả assertions | PASS |
| TC-128 | `tests.test_commerce.CheckoutQuoteTests.test_quote_endpoint` — quote endpoint | Đúng kết quả assertions | PASS |
| TC-129 | `tests.test_commerce.CheckoutQuoteTests.test_total_without_voucher` — total without voucher | Đúng kết quả assertions | PASS |
| TC-130 | `tests.test_commerce.CheckoutQuoteTests.test_unknown_voucher_keeps_total` — unknown voucher keeps total | Đúng kết quả assertions | PASS |
| TC-131 | `tests.test_commerce.CheckoutQuoteTests.test_voucher_lowers_total` — voucher lowers total | Đúng kết quả assertions | PASS |
| TC-132 | `tests.test_commerce.FloatingCartTests.test_adding_several_dishes_stays_on_page_and_reports_the_cart` — adding several dishes stays on page and reports the cart | Đúng kết quả assertions | PASS |
| TC-133 | `tests.test_commerce.FloatingCartTests.test_cart_bar_on_pages_but_not_on_cart_or_checkout` — cart bar on pages but not on cart or checkout | Đúng kết quả assertions | PASS |
| TC-134 | `tests.test_commerce.FloatingCartTests.test_other_restaurant_asks_before_emptying_the_cart` — other restaurant asks before emptying the cart | Đúng kết quả assertions | PASS |
| TC-135 | `tests.test_commerce.FloatingCartTests.test_partners_get_no_cart_bar` — partners get no cart bar | Đúng kết quả assertions | PASS |
| TC-136 | `tests.test_commerce.PaymentOptionTests.test_checkout_offers_cash_and_bank_transfer_as_cards` — checkout offers cash and bank transfer as cards | Đúng kết quả assertions | PASS |
| TC-137 | `tests.test_commerce.PaymentOptionTests.test_demo_wallet_off_by_default` — demo wallet off by default | Đúng kết quả assertions | PASS |
| TC-138 | `tests.test_commerce.PaymentOptionTests.test_static_qr_fallback_and_bank_name` — static qr fallback and bank name | Đúng kết quả assertions | PASS |
| TC-139 | `tests.test_commerce.VoucherPaymentTests.test_cancel_paid_order_refunds_demo` — cancel paid order refunds demo | Đúng kết quả assertions | PASS |
| TC-140 | `tests.test_commerce.VoucherPaymentTests.test_cod_cannot_simulate_wallet` — cod cannot simulate wallet | Đúng kết quả assertions | PASS |
| TC-141 | `tests.test_commerce.VoucherPaymentTests.test_delivery_base_fee` — delivery base fee | Đúng kết quả assertions | PASS |
| TC-142 | `tests.test_commerce.VoucherPaymentTests.test_delivery_extra_distance` — delivery extra distance | Đúng kết quả assertions | PASS |
| TC-143 | `tests.test_commerce.VoucherPaymentTests.test_expired_voucher_rejected` — expired voucher rejected | Đúng kết quả assertions | PASS |
| TC-144 | `tests.test_commerce.VoucherPaymentTests.test_fixed_discount_capped` — fixed discount capped | Đúng kết quả assertions | PASS |
| TC-145 | `tests.test_commerce.VoucherPaymentTests.test_future_voucher_rejected` — future voucher rejected | Đúng kết quả assertions | PASS |
| TC-146 | `tests.test_commerce.VoucherPaymentTests.test_haversine_identical_points_zero` — haversine identical points zero | Đúng kết quả assertions | PASS |
| TC-147 | `tests.test_commerce.VoucherPaymentTests.test_haversine_known_distance` — haversine known distance | Đúng kết quả assertions | PASS |
| TC-148 | `tests.test_commerce.VoucherPaymentTests.test_inactive_voucher_rejected` — inactive voucher rejected | Đúng kết quả assertions | PASS |
| TC-149 | `tests.test_commerce.VoucherPaymentTests.test_new_customer_voucher` — new customer voucher | Đúng kết quả assertions | PASS |
| TC-150 | `tests.test_commerce.VoucherPaymentTests.test_payment_failure_saved_and_retry` — payment failure saved and retry | Đúng kết quả assertions | PASS |
| TC-151 | `tests.test_commerce.VoucherPaymentTests.test_payment_foreign_user_denied` — payment foreign user denied | Đúng kết quả assertions | PASS |
| TC-152 | `tests.test_commerce.VoucherPaymentTests.test_payment_success_saved` — payment success saved | Đúng kết quả assertions | PASS |
| TC-153 | `tests.test_commerce.VoucherPaymentTests.test_percentage_discount` — percentage discount | Đúng kết quả assertions | PASS |
| TC-154 | `tests.test_commerce.VoucherPaymentTests.test_shipping_discount` — shipping discount | Đúng kết quả assertions | PASS |
| TC-155 | `tests.test_commerce.VoucherPaymentTests.test_success_payment_cannot_repeat` — success payment cannot repeat | Đúng kết quả assertions | PASS |
| TC-156 | `tests.test_commerce.VoucherPaymentTests.test_unknown_voucher_rejected` — unknown voucher rejected | Đúng kết quả assertions | PASS |
| TC-157 | `tests.test_commerce.VoucherPaymentTests.test_unpaid_order_cannot_be_accepted` — unpaid order cannot be accepted | Đúng kết quả assertions | PASS |
| TC-158 | `tests.test_commerce.VoucherPaymentTests.test_voucher_minimum_order` — voucher minimum order | Đúng kết quả assertions | PASS |
| TC-159 | `tests.test_commerce.VoucherPaymentTests.test_voucher_per_customer_limit` — voucher per customer limit | Đúng kết quả assertions | PASS |
| TC-160 | `tests.test_commerce.VoucherPaymentTests.test_voucher_total_limit` — voucher total limit | Đúng kết quả assertions | PASS |
| TC-161 | `tests.test_commerce.VoucherPaymentTests.test_voucher_wrong_restaurant` — voucher wrong restaurant | Đúng kết quả assertions | PASS |
| TC-162 | `tests.test_current_location.CurrentLocationListsTests.test_dish_distance_sort_uses_current_position` — dish distance sort uses current position | Đúng kết quả assertions | PASS |
| TC-163 | `tests.test_current_location.CurrentLocationListsTests.test_header_reflects_current_location` — header reflects current location | Đúng kết quả assertions | PASS |
| TC-164 | `tests.test_current_location.CurrentLocationListsTests.test_home_restaurants_follow_the_visitor` — home restaurants follow the visitor | Đúng kết quả assertions | PASS |
| TC-165 | `tests.test_current_location.CurrentLocationListsTests.test_no_position_means_no_distance_sort_instead_of_a_fixed_default` — no position means no distance sort instead of a fixed default | Đúng kết quả assertions | PASS |
| TC-166 | `tests.test_current_location.CurrentLocationListsTests.test_restaurants_nearest_first_with_distance` — restaurants nearest first with distance | Đúng kết quả assertions | PASS |
| TC-167 | `tests.test_current_location.CurrentLocationListsTests.test_saved_address_is_the_fallback_for_customers` — saved address is the fallback for customers | Đúng kết quả assertions | PASS |
| TC-168 | `tests.test_deployment.SecurityHeaderTests.test_permissions_policy_and_error_title` — permissions policy and error title | Đúng kết quả assertions | PASS |
| TC-169 | `tests.test_email_verification.BounceTests.test_changing_email_clears_the_bounce` — changing email clears the bounce | Đúng kết quả assertions | PASS |
| TC-170 | `tests.test_email_verification.BounceTests.test_find_bounce_reads_the_delivery_report` — find bounce reads the delivery report | Đúng kết quả assertions | PASS |
| TC-171 | `tests.test_email_verification.BounceTests.test_refused_at_send_time_shows_email_does_not_exist` — refused at send time shows email does not exist | Đúng kết quả assertions | PASS |
| TC-172 | `tests.test_email_verification.BounceTests.test_status_endpoint_reports_a_bounce` — status endpoint reports a bounce | Đúng kết quả assertions | PASS |
| TC-173 | `tests.test_email_verification.MailboxCheckAtSignUpTests.test_probes_are_rate_limited_per_visitor` — probes are rate limited per visitor | Đúng kết quả assertions | PASS |
| TC-174 | `tests.test_email_verification.MailboxCheckAtSignUpTests.test_sign_up_with_missing_mailbox_is_refused` — sign up with missing mailbox is refused | Đúng kết quả assertions | PASS |
| TC-175 | `tests.test_email_verification.SignUpVerificationTests.test_change_email_still_checked` — change email still checked | Đúng kết quả assertions | PASS |
| TC-176 | `tests.test_email_verification.SignUpVerificationTests.test_change_mistyped_email` — change mistyped email | Đúng kết quả assertions | PASS |
| TC-177 | `tests.test_email_verification.SignUpVerificationTests.test_code_page_labels` — code page labels | Đúng kết quả assertions | PASS |
| TC-178 | `tests.test_email_verification.SignUpVerificationTests.test_confirmed_email_and_phone_stay_taken` — confirmed email and phone stay taken | Đúng kết quả assertions | PASS |
| TC-179 | `tests.test_email_verification.SignUpVerificationTests.test_expired_code_is_refused` — expired code is refused | Đúng kết quả assertions | PASS |
| TC-180 | `tests.test_email_verification.SignUpVerificationTests.test_invalid_email_is_rejected_at_sign_up` — invalid email is rejected at sign up | Đúng kết quả assertions | PASS |
| TC-181 | `tests.test_email_verification.SignUpVerificationTests.test_link_verifies` — link verifies | Đúng kết quả assertions | PASS |
| TC-182 | `tests.test_email_verification.SignUpVerificationTests.test_login_is_blocked_until_verified` — login is blocked until verified | Đúng kết quả assertions | PASS |
| TC-183 | `tests.test_email_verification.SignUpVerificationTests.test_page_without_pending_account_goes_to_login` — page without pending account goes to login | Đúng kết quả assertions | PASS |
| TC-184 | `tests.test_email_verification.SignUpVerificationTests.test_register_sends_code_and_link_but_does_not_log_in` — register sends code and link but does not log in | Đúng kết quả assertions | PASS |
| TC-185 | `tests.test_email_verification.SignUpVerificationTests.test_resend_is_throttled_and_replaces_the_code` — resend is throttled and replaces the code | Đúng kết quả assertions | PASS |
| TC-186 | `tests.test_email_verification.SignUpVerificationTests.test_right_code_verifies_and_logs_in` — right code verifies and logs in | Đúng kết quả assertions | PASS |
| TC-187 | `tests.test_email_verification.SignUpVerificationTests.test_tampered_link_rejected` — tampered link rejected | Đúng kết quả assertions | PASS |
| TC-188 | `tests.test_email_verification.SignUpVerificationTests.test_unconfirmed_sign_up_does_not_keep_the_email` — unconfirmed sign up does not keep the email | Đúng kết quả assertions | PASS |
| TC-189 | `tests.test_email_verification.SignUpVerificationTests.test_unverified_customer_cannot_checkout` — unverified customer cannot checkout | Đúng kết quả assertions | PASS |
| TC-190 | `tests.test_email_verification.SignUpVerificationTests.test_verified_accounts_log_in_normally` — verified accounts log in normally | Đúng kết quả assertions | PASS |
| TC-191 | `tests.test_email_verification.SignUpVerificationTests.test_wrong_codes_are_limited` — wrong codes are limited | Đúng kết quả assertions | PASS |
| TC-192 | `tests.test_hanoi_refresh.HanoiRefreshTests.test_bookings_follow_customer_address` — bookings follow customer address | Đúng kết quả assertions | PASS |
| TC-193 | `tests.test_hanoi_refresh.HanoiRefreshTests.test_cleans_old_duplicated_ward_and_brand` — cleans old duplicated ward and brand | Đúng kết quả assertions | PASS |
| TC-194 | `tests.test_hanoi_refresh.HanoiRefreshTests.test_dry_run_writes_nothing` — dry run writes nothing | Đúng kết quả assertions | PASS |
| TC-195 | `tests.test_hanoi_refresh.HanoiRefreshTests.test_moves_saigon_rows_and_keeps_hanoi_rows` — moves saigon rows and keeps hanoi rows | Đúng kết quả assertions | PASS |
| TC-196 | `tests.test_hanoi_refresh.HanoiRefreshTests.test_saigon_dish_names_are_renamed_with_order_snapshots` — saigon dish names are renamed with order snapshots | Đúng kết quả assertions | PASS |
| TC-197 | `tests.test_hanoi_refresh.ImageCreditsPageTests.test_credits_page_lists_licences` — credits page lists licences | Đúng kết quả assertions | PASS |
| TC-198 | `tests.test_llm_views.PublicFactsTests.test_api_context_never_contains_personal_data` — api context never contains personal data | Đúng kết quả assertions | PASS |
| TC-199 | `tests.test_llm_views.RulesModeDoneTests.test_done_carries_mode_and_no_usage` — done carries mode and no usage | Đúng kết quả assertions | PASS |
| TC-200 | `tests.test_llm_views.WidgetLocalModeTests.test_add_to_cart_card_still_shown` — add to cart card still shown | Đúng kết quả assertions | PASS |
| TC-201 | `tests.test_llm_views.WidgetLocalModeTests.test_all_slots_busy_falls_back_without_calling` — all slots busy falls back without calling | Đúng kết quả assertions | PASS |
| TC-202 | `tests.test_llm_views.WidgetLocalModeTests.test_failure_falls_back_to_rule_answer_with_notice` — failure falls back to rule answer with notice | Đúng kết quả assertions | PASS |
| TC-203 | `tests.test_llm_views.WidgetLocalModeTests.test_history_is_resent` — history is resent | Đúng kết quả assertions | PASS |
| TC-204 | `tests.test_llm_views.WidgetLocalModeTests.test_history_reports_backend` — history reports backend | Đúng kết quả assertions | PASS |
| TC-205 | `tests.test_llm_views.WidgetLocalModeTests.test_keep_alive_status_while_waiting` — keep alive status while waiting | Đúng kết quả assertions | PASS |
| TC-206 | `tests.test_llm_views.WidgetLocalModeTests.test_llm_answer_with_usage` — llm answer with usage | Đúng kết quả assertions | PASS |
| TC-207 | `tests.test_llm_views.WidgetLocalModeTests.test_skipped_call_does_not_extend_the_skip` — skipped call does not extend the skip | Đúng kết quả assertions | PASS |
| TC-208 | `tests.test_llm_views.WidgetLocalModeTests.test_slot_is_released_after_the_call` — slot is released after the call | Đúng kết quả assertions | PASS |
| TC-209 | `tests.test_llm_views.WidgetLocalModeTests.test_staff_also_get_the_operator_detail` — staff also get the operator detail | Đúng kết quả assertions | PASS |
| TC-210 | `tests.test_location_picker.AddressBookMapTests.test_coordinates_are_hidden_fields_filled_by_the_map` — coordinates are hidden fields filled by the map | Đúng kết quả assertions | PASS |
| TC-211 | `tests.test_location_picker.GeoEndpointTests.test_rate_limit` — rate limit | Đúng kết quả assertions | PASS |
| TC-212 | `tests.test_location_picker.GeoEndpointTests.test_search_and_reverse_endpoints` — search and reverse endpoints | Đúng kết quả assertions | PASS |
| TC-213 | `tests.test_location_picker.GeocodingTests.test_everything_down_returns_empty_lists` — everything down returns empty lists | Đúng kết quả assertions | PASS |
| TC-214 | `tests.test_location_picker.GeocodingTests.test_reverse_prefers_street_over_street_furniture` — reverse prefers street over street furniture | Đúng kết quả assertions | PASS |
| TC-215 | `tests.test_location_picker.GeocodingTests.test_reverse_uses_arcgis_when_nominatim_budget_is_taken` — reverse uses arcgis when nominatim budget is taken | Đúng kết quả assertions | PASS |
| TC-216 | `tests.test_location_picker.GeocodingTests.test_search_falls_back_to_arcgis_and_ignores_short_queries` — search falls back to arcgis and ignores short queries | Đúng kết quả assertions | PASS |
| TC-217 | `tests.test_location_picker.GeocodingTests.test_search_uses_photon_dedupes_and_cleans_district` — search uses photon dedupes and cleans district | Đúng kết quả assertions | PASS |
| TC-218 | `tests.test_location_picker.HeaderLabelTests.test_header_shows_picked_address_escaped` — header shows picked address escaped | Đúng kết quả assertions | PASS |
| TC-219 | `tests.test_location_picker.HeaderLabelTests.test_label_without_position_is_ignored` — label without position is ignored | Đúng kết quả assertions | PASS |
| TC-220 | `tests.test_location_picker.HeaderLabelTests.test_saved_addresses_reach_the_picker_for_customers_only` — saved addresses reach the picker for customers only | Đúng kết quả assertions | PASS |
| TC-221 | `tests.test_messaging.AutoReplyTests.test_delivery_fee_and_vouchers` — delivery fee and vouchers | Đúng kết quả assertions | PASS |
| TC-222 | `tests.test_messaging.AutoReplyTests.test_dish_not_on_this_menu_is_a_clear_no` — dish not on this menu is a clear no | Đúng kết quả assertions | PASS |
| TC-223 | `tests.test_messaging.AutoReplyTests.test_dish_price_and_link` — dish price and link | Đúng kết quả assertions | PASS |
| TC-224 | `tests.test_messaging.AutoReplyTests.test_greeting_hours_and_address` — greeting hours and address | Đúng kết quả assertions | PASS |
| TC-225 | `tests.test_messaging.AutoReplyTests.test_ingredients_with_allergen_warning` — ingredients with allergen warning | Đúng kết quả assertions | PASS |
| TC-226 | `tests.test_messaging.AutoReplyTests.test_order_status_uses_this_customer_order` — order status uses this customer order | Đúng kết quả assertions | PASS |
| TC-227 | `tests.test_messaging.AutoReplyTests.test_says_honestly_it_is_automatic` — says honestly it is automatic | Đúng kết quả assertions | PASS |
| TC-228 | `tests.test_messaging.AutoReplyTests.test_unknown_question_escalates_but_stays_auto` — unknown question escalates but stays auto | Đúng kết quả assertions | PASS |
| TC-229 | `tests.test_messaging.ChefAutoReplyTests.test_busy_slot_is_reported` — busy slot is reported | Đúng kết quả assertions | PASS |
| TC-230 | `tests.test_messaging.ChefAutoReplyTests.test_packages_and_schedule` — packages and schedule | Đúng kết quả assertions | PASS |
| TC-231 | `tests.test_messaging.HandOverTests.test_back_to_auto` — back to auto | Đúng kết quả assertions | PASS |
| TC-232 | `tests.test_messaging.HandOverTests.test_complaint_goes_to_a_person_right_away` — complaint goes to a person right away | Đúng kết quả assertions | PASS |
| TC-233 | `tests.test_messaging.HandOverTests.test_customer_asks_for_a_person` — customer asks for a person | Đúng kết quả assertions | PASS |
| TC-234 | `tests.test_messaging.HandOverTests.test_partner_is_notified_once_per_unread_burst` — partner is notified once per unread burst | Đúng kết quả assertions | PASS |
| TC-235 | `tests.test_messaging.HandOverTests.test_partner_reply_takes_over_and_notifies_customer` — partner reply takes over and notifies customer | Đúng kết quả assertions | PASS |
| TC-236 | `tests.test_messaging.HandOverTests.test_validation` — validation | Đúng kết quả assertions | PASS |
| TC-237 | `tests.test_messaging.PrivacyAndPagesTests.test_json_send_and_poll` — json send and poll | Đúng kết quả assertions | PASS |
| TC-238 | `tests.test_messaging.PrivacyAndPagesTests.test_message_text_is_escaped` — message text is escaped | Đúng kết quả assertions | PASS |
| TC-239 | `tests.test_messaging.PrivacyAndPagesTests.test_only_the_two_sides_can_open_it` — only the two sides can open it | Đúng kết quả assertions | PASS |
| TC-240 | `tests.test_messaging.PrivacyAndPagesTests.test_pages_render_with_links_and_unread` — pages render with links and unread | Đúng kết quả assertions | PASS |
| TC-241 | `tests.test_messaging.PrivacyAndPagesTests.test_partners_cannot_start_conversations` — partners cannot start conversations | Đúng kết quả assertions | PASS |
| TC-242 | `tests.test_messaging.PrivacyAndPagesTests.test_start_reuses_one_thread_per_partner` — start reuses one thread per partner | Đúng kết quả assertions | PASS |
| TC-243 | `tests.test_nearby.ChatNearbyOutageTests.test_free_assistant_says_the_map_servers_are_down` — free assistant says the map servers are down | Đúng kết quả assertions | PASS |
| TC-244 | `tests.test_nearby.ImportRealRestaurantsTests.test_detail_page_shows_badge_and_no_ordering` — detail page shows badge and no ordering | Đúng kết quả assertions | PASS |
| TC-245 | `tests.test_nearby.ImportRealRestaurantsTests.test_dry_run_writes_nothing` — dry run writes nothing | Đúng kết quả assertions | PASS |
| TC-246 | `tests.test_nearby.ImportRealRestaurantsTests.test_import_is_idempotent` — import is idempotent | Đúng kết quả assertions | PASS |
| TC-247 | `tests.test_nearby.ImportRealRestaurantsTests.test_imports_real_places_as_listing_only` — imports real places as listing only | Đúng kết quả assertions | PASS |
| TC-248 | `tests.test_nearby.ImportRealRestaurantsTests.test_relocate_demo_moves_saigon_seed_data_to_hanoi` — relocate demo moves saigon seed data to hanoi | Đúng kết quả assertions | PASS |
| TC-249 | `tests.test_nearby.ImportRealRestaurantsTests.test_relocate_runs_even_when_osm_is_unreachable` — relocate runs even when osm is unreachable | Đúng kết quả assertions | PASS |
| TC-250 | `tests.test_nearby.ImportRealRestaurantsTests.test_slug_fits_and_district_is_normalised` — slug fits and district is normalised | Đúng kết quả assertions | PASS |
| TC-251 | `tests.test_nearby.NearbyCachingTests.test_api_rate_limit_per_ip` — api rate limit per ip | Đúng kết quả assertions | PASS |
| TC-252 | `tests.test_nearby.NearbyCachingTests.test_nearby_viewers_and_radii_share_one_upstream_request` — nearby viewers and radii share one upstream request | Đúng kết quả assertions | PASS |
| TC-253 | `tests.test_nearby.NearbyCachingTests.test_overpass_error_remark_counts_as_failure` — overpass error remark counts as failure | Đúng kết quả assertions | PASS |
| TC-254 | `tests.test_nearby.NearbyCachingTests.test_partial_photon_answer_is_not_kept_as_stale_copy` — partial photon answer is not kept as stale copy | Đúng kết quả assertions | PASS |
| TC-255 | `tests.test_nearby.NearbyCachingTests.test_photon_breaker_trips_on_first_overload` — photon breaker trips on first overload | Đúng kết quả assertions | PASS |
| TC-256 | `tests.test_nearby.NearbyCachingTests.test_upstream_budget_falls_back_to_snapshot_or_error` — upstream budget falls back to snapshot or error | Đúng kết quả assertions | PASS |
| TC-257 | `tests.test_nearby.NearbyTests.test_cuisine_guessed_from_name` — cuisine guessed from name | Đúng kết quả assertions | PASS |
| TC-258 | `tests.test_nearby.NearbyTests.test_failed_overpass_is_skipped_for_a_while` — failed overpass is skipped for a while | Đúng kết quả assertions | PASS |
| TC-259 | `tests.test_nearby.NearbyTests.test_map_page_locates_the_visitor_without_a_fixed_default` — map page locates the visitor without a fixed default | Đúng kết quả assertions | PASS |
| TC-260 | `tests.test_nearby.NearbyTests.test_photon_fallback_when_overpass_is_down` — photon fallback when overpass is down | Đúng kết quả assertions | PASS |
| TC-261 | `tests.test_nearby.NearbyTests.test_places_sorted_by_distance_and_suggest_dishes` — places sorted by distance and suggest dishes | Đúng kết quả assertions | PASS |
| TC-262 | `tests.test_nearby.NearbyTests.test_rejects_invalid_coordinates` — rejects invalid coordinates | Đúng kết quả assertions | PASS |
| TC-263 | `tests.test_nearby.NearbyTests.test_reports_error_without_crashing` — reports error without crashing | Đúng kết quả assertions | PASS |
| TC-264 | `tests.test_nearby.NearbyTests.test_serves_stale_copy_when_everything_is_down` — serves stale copy when everything is down | Đúng kết quả assertions | PASS |
| TC-265 | `tests.test_nearby.NearbyTests.test_snapshot_used_offline_only_inside_its_area` — snapshot used offline only inside its area | Đúng kết quả assertions | PASS |
| TC-266 | `tests.test_nearby.WideSnapshotTests.test_already_covered_area_is_not_fetched_again` — already covered area is not fetched again | Đúng kết quả assertions | PASS |
| TC-267 | `tests.test_nearby.WideSnapshotTests.test_partial_run_is_kept_and_resumed` — partial run is kept and resumed | Đúng kết quả assertions | PASS |
| TC-268 | `tests.test_new_features.BankTransferTests.test_cancel_after_transfer_asks_admin_to_refund` — cancel after transfer asks admin to refund | Đúng kết quả assertions | PASS |
| TC-269 | `tests.test_new_features.BankTransferTests.test_cannot_fake_success_on_real_transfer` — cannot fake success on real transfer | Đúng kết quả assertions | PASS |
| TC-270 | `tests.test_new_features.BankTransferTests.test_not_received_lets_customer_report_again` — not received lets customer report again | Đúng kết quả assertions | PASS |
| TC-271 | `tests.test_new_features.BankTransferTests.test_only_admin_confirms_transfer` — only admin confirms transfer | Đúng kết quả assertions | PASS |
| TC-272 | `tests.test_new_features.BankTransferTests.test_order_page_shows_qr` — order page shows qr | Đúng kết quả assertions | PASS |
| TC-273 | `tests.test_new_features.BankTransferTests.test_qr_hidden_without_bank_account` — qr hidden without bank account | Đúng kết quả assertions | PASS |
| TC-274 | `tests.test_new_features.BankTransferTests.test_report_then_admin_confirms_before_restaurant_accepts` — report then admin confirms before restaurant accepts | Đúng kết quả assertions | PASS |
| TC-275 | `tests.test_new_features.BankTransferTests.test_transfer_info_has_amount_and_order_code` — transfer info has amount and order code | Đúng kết quả assertions | PASS |
| TC-276 | `tests.test_new_features.ChefOfferAndVegetarianTests.test_chef_list_filters_vegetarian_type` — chef list filters vegetarian type | Đúng kết quả assertions | PASS |
| TC-277 | `tests.test_new_features.ChefOfferAndVegetarianTests.test_dish_page_shows_offer` — dish page shows offer | Đúng kết quả assertions | PASS |
| TC-278 | `tests.test_new_features.ChefOfferAndVegetarianTests.test_offer_compares_cost_for_people` — offer compares cost for people | Đúng kết quả assertions | PASS |
| TC-279 | `tests.test_new_features.ChefOfferAndVegetarianTests.test_signature_dish_chef_preferred` — signature dish chef preferred | Đúng kết quả assertions | PASS |
| TC-280 | `tests.test_new_features.ChefOfferAndVegetarianTests.test_vegetarian_dish_only_offers_vegetarian_chefs` — vegetarian dish only offers vegetarian chefs | Đúng kết quả assertions | PASS |
| TC-281 | `tests.test_new_features.DinnerAfterLunchTests.test_heavy_lunch_suggests_light_dinner_from_other_category` — heavy lunch suggests light dinner from other category | Đúng kết quả assertions | PASS |
| TC-282 | `tests.test_new_features.DinnerAfterLunchTests.test_no_lunch_no_suggestion` — no lunch no suggestion | Đúng kết quả assertions | PASS |
| TC-283 | `tests.test_new_features.DinnerAfterLunchTests.test_pages_show_dinner_block` — pages show dinner block | Đúng kết quả assertions | PASS |
| TC-284 | `tests.test_new_features.GroupOrderTests.test_assign_existing_items_then_split_bill` — assign existing items then split bill | Đúng kết quả assertions | PASS |
| TC-285 | `tests.test_new_features.GroupOrderTests.test_cart_page_offers_one_click_add_for_next_person` — cart page offers one click add for next person | Đúng kết quả assertions | PASS |
| TC-286 | `tests.test_new_features.GroupOrderTests.test_copy_person_and_suggest_next` — copy person and suggest next | Đúng kết quả assertions | PASS |
| TC-287 | `tests.test_new_features.GroupOrderTests.test_same_dish_for_two_people_kept_separate_and_snapshotted` — same dish for two people kept separate and snapshotted | Đúng kết quả assertions | PASS |
| TC-288 | `tests.test_order_more.OrderMoreTests.test_adding_a_suggestion_keeps_one_restaurant_order` — adding a suggestion keeps one restaurant order | Đúng kết quả assertions | PASS |
| TC-289 | `tests.test_order_more.OrderMoreTests.test_cart_suggests_sides_from_the_same_restaurant` — cart suggests sides from the same restaurant | Đúng kết quả assertions | PASS |
| TC-290 | `tests.test_order_more.OrderMoreTests.test_dish_page_offers_more_from_this_restaurant` — dish page offers more from this restaurant | Đúng kết quả assertions | PASS |
| TC-291 | `tests.test_order_more.OrderMoreTests.test_empty_cart_has_no_suggestions` — empty cart has no suggestions | Đúng kết quả assertions | PASS |
| TC-292 | `tests.test_order_more.OrderMoreTests.test_selector_same_restaurant_only_and_available` — selector same restaurant only and available | Đúng kết quả assertions | PASS |
| TC-293 | `tests.test_order_more.OrderMoreTests.test_similar_dishes_now_come_from_other_restaurants` — similar dishes now come from other restaurants | Đúng kết quả assertions | PASS |
| TC-294 | `tests.test_pdf.PdfExportTests.test_booking_receipt_hidden_from_other_chef` — booking receipt hidden from other chef | Đúng kết quả assertions | PASS |
| TC-295 | `tests.test_pdf.PdfExportTests.test_booking_receipt_with_and_without_quote` — booking receipt with and without quote | Đúng kết quả assertions | PASS |
| TC-296 | `tests.test_pdf.PdfExportTests.test_customer_downloads_own_invoice` — customer downloads own invoice | Đúng kết quả assertions | PASS |
| TC-297 | `tests.test_pdf.PdfExportTests.test_invoice_hidden_from_other_customer_and_other_restaurant` — invoice hidden from other customer and other restaurant | Đúng kết quả assertions | PASS |
| TC-298 | `tests.test_pdf.PdfExportTests.test_invoice_requires_login` — invoice requires login | Đúng kết quả assertions | PASS |
| TC-299 | `tests.test_pdf.PdfExportTests.test_invoice_text_keeps_vietnamese` — invoice text keeps vietnamese | Đúng kết quả assertions | PASS |
| TC-300 | `tests.test_pdf.PdfExportTests.test_report_pdf_for_partners_and_admin` — report pdf for partners and admin | Đúng kết quả assertions | PASS |
| TC-301 | `tests.test_pdf.PdfExportTests.test_report_pdf_forbidden_for_customer` — report pdf forbidden for customer | Đúng kết quả assertions | PASS |
| TC-302 | `tests.test_pdf.PdfExportTests.test_restaurant_and_admin_can_download_invoice` — restaurant and admin can download invoice | Đúng kết quả assertions | PASS |
| TC-303 | `tests.test_pdf.PwaTests.test_manifest_lists_installable_icons` — manifest lists installable icons | Đúng kết quả assertions | PASS |
| TC-304 | `tests.test_pdf.PwaTests.test_offline_page_has_no_personal_data` — offline page has no personal data | Đúng kết quả assertions | PASS |
| TC-305 | `tests.test_pdf.PwaTests.test_pages_link_manifest` — pages link manifest | Đúng kết quả assertions | PASS |
| TC-306 | `tests.test_pdf.PwaTests.test_service_worker_served_from_root_and_never_caches_pages` — service worker served from root and never caches pages | Đúng kết quả assertions | PASS |
| TC-307 | `tests.test_pdf.PwaTests.test_service_worker_works_with_hashed_static_files` — service worker works with hashed static files | Đúng kết quả assertions | PASS |
| TC-308 | `tests.test_permissions.ObjectPermissionTests.test_admin_financial_crud_blocked` — admin financial crud blocked | Đúng kết quả assertions | PASS |
| TC-309 | `tests.test_permissions.ObjectPermissionTests.test_cart_item_owner_enforced` — cart item owner enforced | Đúng kết quả assertions | PASS |
| TC-310 | `tests.test_permissions.ObjectPermissionTests.test_chef_cannot_view_other_booking` — chef cannot view other booking | Đúng kết quả assertions | PASS |
| TC-311 | `tests.test_permissions.ObjectPermissionTests.test_chef_denied_admin_dashboard` — chef denied admin dashboard | Đúng kết quả assertions | PASS |
| TC-312 | `tests.test_permissions.ObjectPermissionTests.test_chef_denied_delivery_dashboard` — chef denied delivery dashboard | Đúng kết quả assertions | PASS |
| TC-313 | `tests.test_permissions.ObjectPermissionTests.test_chef_denied_restaurant_dashboard` — chef denied restaurant dashboard | Đúng kết quả assertions | PASS |
| TC-314 | `tests.test_permissions.ObjectPermissionTests.test_chef_denied_restaurant_menu` — chef denied restaurant menu | Đúng kết quả assertions | PASS |
| TC-315 | `tests.test_permissions.ObjectPermissionTests.test_customer_cannot_view_other_booking` — customer cannot view other booking | Đúng kết quả assertions | PASS |
| TC-316 | `tests.test_permissions.ObjectPermissionTests.test_customer_cannot_view_other_order` — customer cannot view other order | Đúng kết quả assertions | PASS |
| TC-317 | `tests.test_permissions.ObjectPermissionTests.test_customer_checkout_http_flow` — customer checkout http flow | Đúng kết quả assertions | PASS |
| TC-318 | `tests.test_permissions.ObjectPermissionTests.test_customer_denied_admin_dashboard` — customer denied admin dashboard | Đúng kết quả assertions | PASS |
| TC-319 | `tests.test_permissions.ObjectPermissionTests.test_customer_denied_chef_dashboard` — customer denied chef dashboard | Đúng kết quả assertions | PASS |
| TC-320 | `tests.test_permissions.ObjectPermissionTests.test_customer_denied_delivery_dashboard` — customer denied delivery dashboard | Đúng kết quả assertions | PASS |
| TC-321 | `tests.test_permissions.ObjectPermissionTests.test_customer_denied_restaurant_dashboard` — customer denied restaurant dashboard | Đúng kết quả assertions | PASS |
| TC-322 | `tests.test_permissions.ObjectPermissionTests.test_guest_redirected_account` — guest redirected account | Đúng kết quả assertions | PASS |
| TC-323 | `tests.test_permissions.ObjectPermissionTests.test_guest_redirected_admin_dashboard` — guest redirected admin dashboard | Đúng kết quả assertions | PASS |
| TC-324 | `tests.test_permissions.ObjectPermissionTests.test_guest_redirected_bookings` — guest redirected bookings | Đúng kết quả assertions | PASS |
| TC-325 | `tests.test_permissions.ObjectPermissionTests.test_guest_redirected_cart` — guest redirected cart | Đúng kết quả assertions | PASS |
| TC-326 | `tests.test_permissions.ObjectPermissionTests.test_guest_redirected_chef_dashboard` — guest redirected chef dashboard | Đúng kết quả assertions | PASS |
| TC-327 | `tests.test_permissions.ObjectPermissionTests.test_guest_redirected_delivery_dashboard` — guest redirected delivery dashboard | Đúng kết quả assertions | PASS |
| TC-328 | `tests.test_permissions.ObjectPermissionTests.test_guest_redirected_orders` — guest redirected orders | Đúng kết quả assertions | PASS |
| TC-329 | `tests.test_permissions.ObjectPermissionTests.test_guest_redirected_restaurant_dashboard` — guest redirected restaurant dashboard | Đúng kết quả assertions | PASS |
| TC-330 | `tests.test_permissions.ObjectPermissionTests.test_json_order_endpoint_checks_owner` — json order endpoint checks owner | Đúng kết quả assertions | PASS |
| TC-331 | `tests.test_permissions.ObjectPermissionTests.test_locked_session_cannot_access` — locked session cannot access | Đúng kết quả assertions | PASS |
| TC-332 | `tests.test_permissions.ObjectPermissionTests.test_mark_all_notifications_only_own` — mark all notifications only own | Đúng kết quả assertions | PASS |
| TC-333 | `tests.test_permissions.ObjectPermissionTests.test_mutation_get_not_allowed` — mutation get not allowed | Đúng kết quả assertions | PASS |
| TC-334 | `tests.test_permissions.ObjectPermissionTests.test_notification_owner_enforced` — notification owner enforced | Đúng kết quả assertions | PASS |
| TC-335 | `tests.test_permissions.ObjectPermissionTests.test_pending_partner_blocked` — pending partner blocked | Đúng kết quả assertions | PASS |
| TC-336 | `tests.test_permissions.ObjectPermissionTests.test_public_chef_detail_renders` — public chef detail renders | Đúng kết quả assertions | PASS |
| TC-337 | `tests.test_permissions.ObjectPermissionTests.test_public_dish_detail_renders` — public dish detail renders | Đúng kết quả assertions | PASS |
| TC-338 | `tests.test_permissions.ObjectPermissionTests.test_public_home_renders` — public home renders | Đúng kết quả assertions | PASS |
| TC-339 | `tests.test_permissions.ObjectPermissionTests.test_restaurant_cannot_edit_other_dish` — restaurant cannot edit other dish | Đúng kết quả assertions | PASS |
| TC-340 | `tests.test_permissions.ObjectPermissionTests.test_restaurant_cannot_view_other_order` — restaurant cannot view other order | Đúng kết quả assertions | PASS |
| TC-341 | `tests.test_permissions.ObjectPermissionTests.test_restaurant_denied_admin_dashboard` — restaurant denied admin dashboard | Đúng kết quả assertions | PASS |
| TC-342 | `tests.test_permissions.ObjectPermissionTests.test_restaurant_denied_chef_dashboard` — restaurant denied chef dashboard | Đúng kết quả assertions | PASS |
| TC-343 | `tests.test_permissions.ObjectPermissionTests.test_restaurant_denied_delivery_dashboard` — restaurant denied delivery dashboard | Đúng kết quả assertions | PASS |
| TC-344 | `tests.test_permissions.ObjectPermissionTests.test_search_keyword` — search keyword | Đúng kết quả assertions | PASS |
| TC-345 | `tests.test_permissions.ObjectPermissionTests.test_search_price_filter` — search price filter | Đúng kết quả assertions | PASS |
| TC-346 | `tests.test_permissions.ObjectPermissionTests.test_search_price_sort` — search price sort | Đúng kết quả assertions | PASS |
| TC-347 | `tests.test_permissions.ObjectPermissionTests.test_search_restaurant_filter` — search restaurant filter | Đúng kết quả assertions | PASS |
| TC-348 | `tests.test_permissions.ObjectPermissionTests.test_shipper_denied_admin_dashboard` — shipper denied admin dashboard | Đúng kết quả assertions | PASS |
| TC-349 | `tests.test_permissions.ObjectPermissionTests.test_shipper_denied_chef_dashboard` — shipper denied chef dashboard | Đúng kết quả assertions | PASS |
| TC-350 | `tests.test_permissions.ObjectPermissionTests.test_shipper_denied_restaurant_dashboard` — shipper denied restaurant dashboard | Đúng kết quả assertions | PASS |
| TC-351 | `tests.test_permissions.ObjectPermissionTests.test_shipper_denied_restaurant_menu` — shipper denied restaurant menu | Đúng kết quả assertions | PASS |
| TC-352 | `tests.test_qa_fixes.ChefBusyTests.test_check_free_slot` — check free slot | Đúng kết quả assertions | PASS |
| TC-353 | `tests.test_qa_fixes.ChefBusyTests.test_check_reports_busy_slot_with_the_day_schedule` — check reports busy slot with the day schedule | Đúng kết quả assertions | PASS |
| TC-354 | `tests.test_qa_fixes.ChefBusyTests.test_requested_only_bookings_do_not_block` — requested only bookings do not block | Đúng kết quả assertions | PASS |
| TC-355 | `tests.test_qa_fixes.ChefBusyTests.test_service_raises_busy_code` — service raises busy code | Đúng kết quả assertions | PASS |
| TC-356 | `tests.test_qa_fixes.ChefBusyTests.test_submit_on_busy_time_shows_message_next_to_time_field` — submit on busy time shows message next to time field | Đúng kết quả assertions | PASS |
| TC-357 | `tests.test_qa_fixes.DisplayFixTests.test_admin_names_are_readable` — admin names are readable | Đúng kết quả assertions | PASS |
| TC-358 | `tests.test_qa_fixes.DisplayFixTests.test_header_uses_default_address` — header uses default address | Đúng kết quả assertions | PASS |
| TC-359 | `tests.test_qa_fixes.DisplayFixTests.test_logged_in_user_skips_login_form` — logged in user skips login form | Đúng kết quả assertions | PASS |
| TC-360 | `tests.test_qa_fixes.DisplayFixTests.test_min_value_message_has_no_stray_space` — min value message has no stray space | Đúng kết quả assertions | PASS |
| TC-361 | `tests.test_qa_fixes.DisplayFixTests.test_partner_header_has_no_delivery_picker_or_newcomer_banner` — partner header has no delivery picker or newcomer banner | Đúng kết quả assertions | PASS |
| TC-362 | `tests.test_qa_fixes.DisplayFixTests.test_password_too_short_in_vietnamese` — password too short in vietnamese | Đúng kết quả assertions | PASS |
| TC-363 | `tests.test_qa_fixes.DisplayFixTests.test_pending_booking_says_waiting_for_quote` — pending booking says waiting for quote | Đúng kết quả assertions | PASS |
| TC-364 | `tests.test_qa_fixes.DisplayFixTests.test_profile_forms_do_not_ask_for_image_paths` — profile forms do not ask for image paths | Đúng kết quả assertions | PASS |
| TC-365 | `tests.test_qa_fixes.DisplayFixTests.test_review_and_complaint_forms_have_distinct_ids` — review and complaint forms have distinct ids | Đúng kết quả assertions | PASS |
| TC-366 | `tests.test_qa_fixes.DisplayFixTests.test_weekdays_have_names` — weekdays have names | Đúng kết quả assertions | PASS |
| TC-367 | `tests.test_qa_fixes.MoneyFormatTests.test_vietnamese_thousands_separator` — vietnamese thousands separator | Đúng kết quả assertions | PASS |
| TC-368 | `tests.test_qa_fixes.NoDefaultPositionTests.test_address_page_does_not_start_at_greenwich` — address page does not start at greenwich | Đúng kết quả assertions | PASS |
| TC-369 | `tests.test_qa_fixes.NoDefaultPositionTests.test_new_address_needs_a_real_pin` — new address needs a real pin | Đúng kết quả assertions | PASS |
| TC-370 | `tests.test_qa_fixes.OrderCrossRoleNotificationTests.test_restaurant_and_shipper_follow_the_delivery` — restaurant and shipper follow the delivery | Đúng kết quả assertions | PASS |
| TC-371 | `tests.test_qa_fixes.OrderCrossRoleNotificationTests.test_shippers_in_the_area_are_told_when_an_order_is_ready` — shippers in the area are told when an order is ready | Đúng kết quả assertions | PASS |
| TC-372 | `tests.test_qa_fixes.PartnerNavigationTests.test_add_to_cart_hidden_for_partners` — add to cart hidden for partners | Đúng kết quả assertions | PASS |
| TC-373 | `tests.test_qa_fixes.PartnerNavigationTests.test_chef_booking_buttons_only_for_customers` — chef booking buttons only for customers | Đúng kết quả assertions | PASS |
| TC-374 | `tests.test_qa_fixes.PartnerNavigationTests.test_chef_has_no_orders_link` — chef has no orders link | Đúng kết quả assertions | PASS |
| TC-375 | `tests.test_qa_fixes.PartnerNavigationTests.test_customer_keeps_cart_and_support_links` — customer keeps cart and support links | Đúng kết quả assertions | PASS |
| TC-376 | `tests.test_qa_fixes.PartnerNavigationTests.test_partners_do_not_see_customer_only_links` — partners do not see customer only links | Đúng kết quả assertions | PASS |
| TC-377 | `tests.test_qa_fixes.PartnerNavigationTests.test_rejected_partner_is_told_so` — rejected partner is told so | Đúng kết quả assertions | PASS |
| TC-378 | `tests.test_qa_fixes.PartnerNotificationTests.test_new_booking_reaches_chef` — new booking reaches chef | Đúng kết quả assertions | PASS |
| TC-379 | `tests.test_qa_fixes.PartnerNotificationTests.test_new_order_reaches_restaurant_list_and_live_toast` — new order reaches restaurant list and live toast | Đúng kết quả assertions | PASS |
| TC-380 | `tests.test_qa_fixes.PartnerNotificationTests.test_other_restaurant_gets_nothing` — other restaurant gets nothing | Đúng kết quả assertions | PASS |
| TC-381 | `tests.test_qa_fixes.PartnerNotificationTests.test_page_carries_role_for_poll_speed` — page carries role for poll speed | Đúng kết quả assertions | PASS |
| TC-382 | `tests.test_qa_fixes.ReviewDisplayTests.test_existing_review_is_shown_and_editable` — existing review is shown and editable | Đúng kết quả assertions | PASS |
| TC-383 | `tests.test_qa_fixes.ShipperLimitTests.test_shipper_cannot_hold_more_than_limit` — shipper cannot hold more than limit | Đúng kết quả assertions | PASS |
| TC-384 | `tests.test_recommendations.RecommendationTests.test_avoid_allergen_hard_filter` — avoid allergen hard filter | Đúng kết quả assertions | PASS |
| TC-385 | `tests.test_recommendations.RecommendationTests.test_avoid_unknown_ingredients_excluded` — avoid unknown ingredients excluded | Đúng kết quả assertions | PASS |
| TC-386 | `tests.test_recommendations.RecommendationTests.test_budget_hard_filter` — budget hard filter | Đúng kết quả assertions | PASS |
| TC-387 | `tests.test_recommendations.RecommendationTests.test_budget_per_person` — budget per person | Đúng kết quả assertions | PASS |
| TC-388 | `tests.test_recommendations.RecommendationTests.test_calorie_limit_enforced` — calorie limit enforced | Đúng kết quả assertions | PASS |
| TC-389 | `tests.test_recommendations.RecommendationTests.test_child_portion_configurable` — child portion configurable | Đúng kết quả assertions | PASS |
| TC-390 | `tests.test_recommendations.RecommendationTests.test_children_count_as_half_portion` — children count as half portion | Đúng kết quả assertions | PASS |
| TC-391 | `tests.test_recommendations.RecommendationTests.test_closed_restaurant_excluded` — closed restaurant excluded | Đúng kết quả assertions | PASS |
| TC-392 | `tests.test_recommendations.RecommendationTests.test_component_scores_normalized` — component scores normalized | Đúng kết quả assertions | PASS |
| TC-393 | `tests.test_recommendations.RecommendationTests.test_empty_when_no_budget_match` — empty when no budget match | Đúng kết quả assertions | PASS |
| TC-394 | `tests.test_recommendations.RecommendationTests.test_feedback_affects_next_ranking` — feedback affects next ranking | Đúng kết quả assertions | PASS |
| TC-395 | `tests.test_recommendations.RecommendationTests.test_guest_cold_start_has_results` — guest cold start has results | Đúng kết quả assertions | PASS |
| TC-396 | `tests.test_recommendations.RecommendationTests.test_invalid_criteria_rejected` — invalid criteria rejected | Đúng kết quả assertions | PASS |
| TC-397 | `tests.test_recommendations.RecommendationTests.test_menu_estimate_scales_with_children` — menu estimate scales with children | Đúng kết quả assertions | PASS |
| TC-398 | `tests.test_recommendations.RecommendationTests.test_menu_estimate_within_budget` — menu estimate within budget | Đúng kết quả assertions | PASS |
| TC-399 | `tests.test_recommendations.RecommendationTests.test_missing_calories_not_claimed` — missing calories not claimed | Đúng kết quả assertions | PASS |
| TC-400 | `tests.test_recommendations.RecommendationTests.test_missing_location_does_not_assume_demo_city` — missing location does not assume demo city | Đúng kết quả assertions | PASS |
| TC-401 | `tests.test_recommendations.RecommendationTests.test_preference_avoid_persisted` — preference avoid persisted | Đúng kết quả assertions | PASS |
| TC-402 | `tests.test_recommendations.RecommendationTests.test_preference_category_affects_score` — preference category affects score | Đúng kết quả assertions | PASS |
| TC-403 | `tests.test_recommendations.RecommendationTests.test_query_and_results_persist` — query and results persist | Đúng kết quả assertions | PASS |
| TC-404 | `tests.test_recommendations.RecommendationTests.test_scores_ranked` — scores ranked | Đúng kết quả assertions | PASS |
| TC-405 | `tests.test_recommendations.RecommendationTests.test_too_many_children_rejected` — too many children rejected | Đúng kết quả assertions | PASS |
| TC-406 | `tests.test_recommendations.RecommendationTests.test_unavailable_dish_excluded` — unavailable dish excluded | Đúng kết quả assertions | PASS |
| TC-407 | `tests.test_recommendations.RecommendationTests.test_unknown_ingredients_warning` — unknown ingredients warning | Đúng kết quả assertions | PASS |
| TC-408 | `tests.test_recommendations.RecommendationTests.test_user_location_filters_distant_restaurants` — user location filters distant restaurants | Đúng kết quả assertions | PASS |
| TC-409 | `tests.test_recommendations.RecommendationTests.test_vegetarian_hard_filter` — vegetarian hard filter | Đúng kết quả assertions | PASS |
| TC-410 | `tests.test_tracking.ShipperLocationTests.test_almost_there_notification_fires_once_within_300_m` — almost there notification fires once within 300 m | Đúng kết quả assertions | PASS |
| TC-411 | `tests.test_tracking.ShipperLocationTests.test_customer_notifications_name_the_shipper_and_the_step` — customer notifications name the shipper and the step | Đúng kết quả assertions | PASS |
| TC-412 | `tests.test_tracking.ShipperLocationTests.test_customer_sees_position_distance_and_eta` — customer sees position distance and eta | Đúng kết quả assertions | PASS |
| TC-413 | `tests.test_tracking.ShipperLocationTests.test_gps_chip_only_while_delivering` — gps chip only while delivering | Đúng kết quả assertions | PASS |
| TC-414 | `tests.test_tracking.ShipperLocationTests.test_invalid_coordinates_and_other_roles_are_rejected` — invalid coordinates and other roles are rejected | Đúng kết quả assertions | PASS |
| TC-415 | `tests.test_tracking.ShipperLocationTests.test_no_tracking_before_a_shipper_or_after_delivery` — no tracking before a shipper or after delivery | Đúng kết quả assertions | PASS |
| TC-416 | `tests.test_tracking.ShipperLocationTests.test_old_position_is_marked_stale` — old position is marked stale | Đúng kết quả assertions | PASS |
| TC-417 | `tests.test_tracking.ShipperLocationTests.test_other_customers_cannot_read_the_position` — other customers cannot read the position | Đúng kết quả assertions | PASS |
| TC-418 | `tests.test_tracking.ShipperLocationTests.test_position_is_not_kept_while_idle` — position is not kept while idle | Đúng kết quả assertions | PASS |
| TC-419 | `tests.test_validation.ValidationTests.test_banner_external_script_link_rejected` — banner external script link rejected | Đúng kết quả assertions | PASS |
| TC-420 | `tests.test_validation.ValidationTests.test_dayoff_cannot_override_confirmed_booking` — dayoff cannot override confirmed booking | Đúng kết quả assertions | PASS |
| TC-421 | `tests.test_validation.ValidationTests.test_nan_system_setting_rejected` — nan system setting rejected | Đúng kết quả assertions | PASS |
| TC-422 | `tests.test_validation.ValidationTests.test_negative_system_setting_rejected` — negative system setting rejected | Đúng kết quả assertions | PASS |
| TC-423 | `tests.test_validation.ValidationTests.test_non_numeric_system_setting_rejected` — non numeric system setting rejected | Đúng kết quả assertions | PASS |
| TC-424 | `tests.test_validation.ValidationTests.test_upload_script_not_image` — upload script not image | Đúng kết quả assertions | PASS |
| TC-425 | `tests.test_validation.ValidationTests.test_upload_valid_png` — upload valid png | Đúng kết quả assertions | PASS |
| TC-426 | `tests.test_voucher_options.VoucherOptionTests.test_cart_page_shows_best_voucher` — cart page shows best voucher | Đúng kết quả assertions | PASS |
| TC-427 | `tests.test_voucher_options.VoucherOptionTests.test_checkout_quote_lists_vouchers_and_explains_the_applied_one` — checkout quote lists vouchers and explains the applied one | Đúng kết quả assertions | PASS |
| TC-428 | `tests.test_voucher_options.VoucherOptionTests.test_codes_the_customer_cannot_use_are_hidden` — codes the customer cannot use are hidden | Đúng kết quả assertions | PASS |
| TC-429 | `tests.test_voucher_options.VoucherOptionTests.test_grouped_amounts_and_best_per_group` — grouped amounts and best per group | Đúng kết quả assertions | PASS |
| TC-430 | `tests.test_voucher_options.VoucherOptionTests.test_headline_and_terms` — headline and terms | Đúng kết quả assertions | PASS |
| TC-431 | `tests.test_voucher_options.VoucherOptionTests.test_promotions_page_shows_percent_and_cap` — promotions page shows percent and cap | Đúng kết quả assertions | PASS |
| TC-432 | `tests.test_voucher_options.VoucherOptionTests.test_reasons_when_not_usable_yet` — reasons when not usable yet | Đúng kết quả assertions | PASS |
| TC-433 | `tests.test_voucher_options.VoucherStackingTests.test_checkout_records_each_voucher` — checkout records each voucher | Đúng kết quả assertions | PASS |
| TC-434 | `tests.test_voucher_options.VoucherStackingTests.test_checkout_rejects_unusable_code` — checkout rejects unusable code | Đúng kết quả assertions | PASS |
| TC-435 | `tests.test_voucher_options.VoucherStackingTests.test_order_page_lists_every_code` — order page lists every code | Đúng kết quả assertions | PASS |
| TC-436 | `tests.test_voucher_options.VoucherStackingTests.test_second_code_of_a_group_replaces_the_first` — second code of a group replaces the first | Đúng kết quả assertions | PASS |
| TC-437 | `tests.test_voucher_options.VoucherStackingTests.test_three_codes_stack` — three codes stack | Đúng kết quả assertions | PASS |
| TC-438 | `tests.test_voucher_options.VoucherStackingTests.test_unusable_code_is_explained_and_others_kept` — unusable code is explained and others kept | Đúng kết quả assertions | PASS |
| TC-439 | `tests.test_workflows.BookingWorkflowTests.test_adjacent_bookings_allowed` — adjacent bookings allowed | Đúng kết quả assertions | PASS |
| TC-440 | `tests.test_workflows.BookingWorkflowTests.test_booking_children_count_toward_package_limit` — booking children count toward package limit | Đúng kết quả assertions | PASS |
| TC-441 | `tests.test_workflows.BookingWorkflowTests.test_booking_creates_history` — booking creates history | Đúng kết quả assertions | PASS |
| TC-442 | `tests.test_workflows.BookingWorkflowTests.test_booking_day_off_rejected` — booking day off rejected | Đúng kết quả assertions | PASS |
| TC-443 | `tests.test_workflows.BookingWorkflowTests.test_booking_district_rejected` — booking district rejected | Đúng kết quả assertions | PASS |
| TC-444 | `tests.test_workflows.BookingWorkflowTests.test_booking_invalid_state_rejected` — booking invalid state rejected | Đúng kết quả assertions | PASS |
| TC-445 | `tests.test_workflows.BookingWorkflowTests.test_booking_low_budget_rejected` — booking low budget rejected | Đúng kết quả assertions | PASS |
| TC-446 | `tests.test_workflows.BookingWorkflowTests.test_booking_outside_working_hours` — booking outside working hours | Đúng kết quả assertions | PASS |
| TC-447 | `tests.test_workflows.BookingWorkflowTests.test_booking_past_rejected` — booking past rejected | Đúng kết quả assertions | PASS |
| TC-448 | `tests.test_workflows.BookingWorkflowTests.test_booking_people_limit` — booking people limit | Đúng kết quả assertions | PASS |
| TC-449 | `tests.test_workflows.BookingWorkflowTests.test_booking_short_lead_rejected` — booking short lead rejected | Đúng kết quả assertions | PASS |
| TC-450 | `tests.test_workflows.BookingWorkflowTests.test_booking_stores_children` — booking stores children | Đúng kết quả assertions | PASS |
| TC-451 | `tests.test_workflows.BookingWorkflowTests.test_booking_unapproved_chef_rejected` — booking unapproved chef rejected | Đúng kết quả assertions | PASS |
| TC-452 | `tests.test_workflows.BookingWorkflowTests.test_chef_cannot_self_confirm_completion` — chef cannot self confirm completion | Đúng kết quả assertions | PASS |
| TC-453 | `tests.test_workflows.BookingWorkflowTests.test_chef_cannot_start_before_appointment` — chef cannot start before appointment | Đúng kết quả assertions | PASS |
| TC-454 | `tests.test_workflows.BookingWorkflowTests.test_confirmed_booking_blocks_overlap` — confirmed booking blocks overlap | Đúng kết quả assertions | PASS |
| TC-455 | `tests.test_workflows.BookingWorkflowTests.test_customer_supplies_ingredients_zero_fee` — customer supplies ingredients zero fee | Đúng kết quả assertions | PASS |
| TC-456 | `tests.test_workflows.BookingWorkflowTests.test_entire_booking_workflow` — entire booking workflow | Đúng kết quả assertions | PASS |
| TC-457 | `tests.test_workflows.BookingWorkflowTests.test_negative_quote_rejected` — negative quote rejected | Đúng kết quả assertions | PASS |
| TC-458 | `tests.test_workflows.BookingWorkflowTests.test_other_chef_cannot_quote` — other chef cannot quote | Đúng kết quả assertions | PASS |
| TC-459 | `tests.test_workflows.BookingWorkflowTests.test_other_customer_cannot_confirm` — other customer cannot confirm | Đúng kết quả assertions | PASS |
| TC-460 | `tests.test_workflows.BookingWorkflowTests.test_quote_breakdown_total` — quote breakdown total | Đúng kết quả assertions | PASS |
| TC-461 | `tests.test_workflows.BookingWorkflowTests.test_quote_total_negative_rejected` — quote total negative rejected | Đúng kết quả assertions | PASS |
| TC-462 | `tests.test_workflows.BookingWorkflowTests.test_quote_version_history` — quote version history | Đúng kết quả assertions | PASS |
| TC-463 | `tests.test_workflows.BookingWorkflowTests.test_request_quote_revision` — request quote revision | Đúng kết quả assertions | PASS |
| TC-464 | `tests.test_workflows.BookingWorkflowTests.test_stale_quote_confirmation_rejected` — stale quote confirmation rejected | Đúng kết quả assertions | PASS |
| TC-465 | `tests.test_workflows.OrderWorkflowTests.test_cancel_order_restores_stock` — cancel order restores stock | Đúng kết quả assertions | PASS |
| TC-466 | `tests.test_workflows.OrderWorkflowTests.test_complaint_foreign_transaction_denied` — complaint foreign transaction denied | Đúng kết quả assertions | PASS |
| TC-467 | `tests.test_workflows.OrderWorkflowTests.test_complaint_persisted` — complaint persisted | Đúng kết quả assertions | PASS |
| TC-468 | `tests.test_workflows.OrderWorkflowTests.test_customer_cannot_accept_order` — customer cannot accept order | Đúng kết quả assertions | PASS |
| TC-469 | `tests.test_workflows.OrderWorkflowTests.test_customer_cannot_cancel_preparing` — customer cannot cancel preparing | Đúng kết quả assertions | PASS |
| TC-470 | `tests.test_workflows.OrderWorkflowTests.test_entire_order_workflow` — entire order workflow | Đúng kết quả assertions | PASS |
| TC-471 | `tests.test_workflows.OrderWorkflowTests.test_order_cannot_skip_states` — order cannot skip states | Đúng kết quả assertions | PASS |
| TC-472 | `tests.test_workflows.OrderWorkflowTests.test_other_customer_cannot_cancel` — other customer cannot cancel | Đúng kết quả assertions | PASS |
| TC-473 | `tests.test_workflows.OrderWorkflowTests.test_other_restaurant_cannot_accept` — other restaurant cannot accept | Đúng kết quả assertions | PASS |
| TC-474 | `tests.test_workflows.OrderWorkflowTests.test_reject_order_restores_stock` — reject order restores stock | Đúng kết quả assertions | PASS |
| TC-475 | `tests.test_workflows.OrderWorkflowTests.test_revenue_completed_from_database` — revenue completed from database | Đúng kết quả assertions | PASS |
| TC-476 | `tests.test_workflows.OrderWorkflowTests.test_revenue_excludes_cancelled` — revenue excludes cancelled | Đúng kết quả assertions | PASS |
| TC-477 | `tests.test_workflows.OrderWorkflowTests.test_review_completed_order` — review completed order | Đúng kết quả assertions | PASS |
| TC-478 | `tests.test_workflows.OrderWorkflowTests.test_review_other_customers_order_denied` — review other customers order denied | Đúng kết quả assertions | PASS |
| TC-479 | `tests.test_workflows.OrderWorkflowTests.test_review_outside_star_range` — review outside star range | Đúng kết quả assertions | PASS |
| TC-480 | `tests.test_workflows.OrderWorkflowTests.test_review_unfinished_order_rejected` — review unfinished order rejected | Đúng kết quả assertions | PASS |
| TC-481 | `tests.test_workflows.OrderWorkflowTests.test_review_updated_without_duplicate` — review updated without duplicate | Đúng kết quả assertions | PASS |
| TC-482 | `tests.test_workflows.OrderWorkflowTests.test_shipper_claim_unique` — shipper claim unique | Đúng kết quả assertions | PASS |
| TC-483 | `tests.test_workflows.OrderWorkflowTests.test_shipper_district_enforced` — shipper district enforced | Đúng kết quả assertions | PASS |
| TC-484 | `tests.test_workflows.OrderWorkflowTests.test_unassigned_shipper_cannot_update` — unassigned shipper cannot update | Đúng kết quả assertions | PASS |
| TC-485 | `tests.test_workflows.OrderWorkflowTests.test_unavailable_shipper_cannot_claim` — unavailable shipper cannot claim | Đúng kết quả assertions | PASS |
| TC-486 | `tests.test_workflows.OrderWorkflowTests.test_unready_order_cannot_claim` — unready order cannot claim | Đúng kết quả assertions | PASS |
| TC-487 | `tests.test_chat_service.BuildMessagesTests.test_json_phrase_never_leaves` — json phrase never leaves | Đúng kết quả assertions | PASS |
| TC-488 | `tests.test_chat_service.BuildMessagesTests.test_order_with_context` — order with context | Đúng kết quả assertions | PASS |
| TC-489 | `tests.test_chat_service.BuildMessagesTests.test_without_context` — without context | Đúng kết quả assertions | PASS |
| TC-490 | `tests.test_chat_service.ChatServiceTests.test_history_is_trimmed_and_sessions_are_separate` — history is trimmed and sessions are separate | Đúng kết quả assertions | PASS |
| TC-491 | `tests.test_chat_service.ChatServiceTests.test_stores_only_successful_turns` — stores only successful turns | Đúng kết quả assertions | PASS |
| TC-492 | `tests.test_chat_service.HistoryStoreTests.test_evicts_least_recently_used_session` — evicts least recently used session | Đúng kết quả assertions | PASS |
| TC-493 | `tests.test_chat_service.HistoryStoreTests.test_per_session_cap_and_copies` — per session cap and copies | Đúng kết quả assertions | PASS |
| TC-494 | `tests.test_chat_service.SystemPromptTests.test_missing_or_unsafe_prompt_is_a_config_error` — missing or unsafe prompt is a config error | Đúng kết quả assertions | PASS |
| TC-495 | `tests.test_chat_service.SystemPromptTests.test_project_prompt_loads` — project prompt loads | Đúng kết quả assertions | PASS |
| TC-496 | `tests.test_chat_service.TrimHistoryTests.test_does_not_mutate_input` — does not mutate input | Đúng kết quả assertions | PASS |
| TC-497 | `tests.test_chat_service.TrimHistoryTests.test_edge_cases` — edge cases | Đúng kết quả assertions | PASS |
| TC-498 | `tests.test_chat_service.TrimHistoryTests.test_keeps_last_messages_and_starts_with_user` — keeps last messages and starts with user | Đúng kết quả assertions | PASS |
| TC-499 | `tests.test_concurrency.ConcurrencyTests.test_last_stock_cannot_be_oversold` — last stock cannot be oversold | Đúng kết quả assertions | PASS |
| TC-500 | `tests.test_concurrency.ConcurrencyTests.test_last_voucher_use_atomic` — last voucher use atomic | Đúng kết quả assertions | PASS |
| TC-501 | `tests.test_concurrency.ConcurrencyTests.test_two_overlapping_booking_confirmations` — two overlapping booking confirmations | Đúng kết quả assertions | PASS |
| TC-502 | `tests.test_concurrency.ConcurrencyTests.test_two_shippers_only_one_claim` — two shippers only one claim | Đúng kết quả assertions | PASS |
| TC-503 | `tests.test_current_location.CookieParsingTests.test_invalid_values_are_ignored` — invalid values are ignored | Đúng kết quả assertions | PASS |
| TC-504 | `tests.test_current_location.CookieParsingTests.test_valid_and_rounded` — valid and rounded | Đúng kết quả assertions | PASS |
| TC-505 | `tests.test_deployment.ClientIpTests.test_axes_uses_the_same_address` — axes uses the same address | Đúng kết quả assertions | PASS |
| TC-506 | `tests.test_deployment.ClientIpTests.test_missing_or_invalid_header_falls_back_to_remote_addr` — missing or invalid header falls back to remote addr | Đúng kết quả assertions | PASS |
| TC-507 | `tests.test_deployment.ClientIpTests.test_one_proxy_uses_right_most_entry` — one proxy uses right most entry | Đúng kết quả assertions | PASS |
| TC-508 | `tests.test_deployment.ClientIpTests.test_rate_limit_key_groups_ipv6_by_64` — rate limit key groups ipv6 by 64 | Đúng kết quả assertions | PASS |
| TC-509 | `tests.test_deployment.ClientIpTests.test_two_proxies_skip_the_trusted_hop` — two proxies skip the trusted hop | Đúng kết quả assertions | PASS |
| TC-510 | `tests.test_deployment.ClientIpTests.test_without_proxy_header_is_ignored` — without proxy header is ignored | Đúng kết quả assertions | PASS |
| TC-511 | `tests.test_deployment.MediaUrlTests.test_error_templates_exist` — error templates exist | Đúng kết quả assertions | PASS |
| TC-512 | `tests.test_deployment.MediaUrlTests.test_production_leaves_media_to_nginx` — production leaves media to nginx | Đúng kết quả assertions | PASS |
| TC-513 | `tests.test_deployment.MediaUrlTests.test_serve_media_for_demo` — serve media for demo | Đúng kết quả assertions | PASS |
| TC-514 | `tests.test_deployment.SecretKeyGuardTests.test_non_boolean_debug_from_tools_is_ignored` — non boolean debug from tools is ignored | Đúng kết quả assertions | PASS |
| TC-515 | `tests.test_deployment.SecretKeyGuardTests.test_os_environment_wins_over_dotenv_and_production_defaults` — os environment wins over dotenv and production defaults | Đúng kết quả assertions | PASS |
| TC-516 | `tests.test_deployment.SecretKeyGuardTests.test_placeholders_and_short_keys_are_insecure` — placeholders and short keys are insecure | Đúng kết quả assertions | PASS |
| TC-517 | `tests.test_deployment.SecretKeyGuardTests.test_production_refuses_placeholder_key` — production refuses placeholder key | Đúng kết quả assertions | PASS |
| TC-518 | `tests.test_email_verification.EmailDomainTests.test_dns_outage_does_not_block_sign_up` — dns outage does not block sign up | Đúng kết quả assertions | PASS |
| TC-519 | `tests.test_email_verification.EmailDomainTests.test_domain_with_mx_is_accepted` — domain with mx is accepted | Đúng kết quả assertions | PASS |
| TC-520 | `tests.test_email_verification.EmailDomainTests.test_domain_without_mx_but_with_address_is_accepted` — domain without mx but with address is accepted | Đúng kết quả assertions | PASS |
| TC-521 | `tests.test_email_verification.EmailDomainTests.test_missing_domain_is_rejected` — missing domain is rejected | Đúng kết quả assertions | PASS |
| TC-522 | `tests.test_email_verification.EmailDomainTests.test_null_mx_and_no_address_are_rejected` — null mx and no address are rejected | Đúng kết quả assertions | PASS |
| TC-523 | `tests.test_email_verification.EmailDomainTests.test_results_are_cached` — results are cached | Đúng kết quả assertions | PASS |
| TC-524 | `tests.test_email_verification.EmailFormatTests.test_invalid_addresses` — invalid addresses | Đúng kết quả assertions | PASS |
| TC-525 | `tests.test_email_verification.EmailFormatTests.test_typos_and_disposable` — typos and disposable | Đúng kết quả assertions | PASS |
| TC-526 | `tests.test_email_verification.EmailFormatTests.test_valid_addresses` — valid addresses | Đúng kết quả assertions | PASS |
| TC-527 | `tests.test_email_verification.MailboxProbeTests.test_blocked_port_25_steps_aside_quickly` — blocked port 25 steps aside quickly | Đúng kết quả assertions | PASS |
| TC-528 | `tests.test_email_verification.MailboxProbeTests.test_catch_all_server_is_unknown_not_exists` — catch all server is unknown not exists | Đúng kết quả assertions | PASS |
| TC-529 | `tests.test_email_verification.MailboxProbeTests.test_existing_mailbox_passes` — existing mailbox passes | Đúng kết quả assertions | PASS |
| TC-530 | `tests.test_email_verification.MailboxProbeTests.test_missing_mailbox_says_email_does_not_exist` — missing mailbox says email does not exist | Đúng kết quả assertions | PASS |
| TC-531 | `tests.test_email_verification.MailboxProbeTests.test_policy_refusal_is_not_reported_as_missing` — policy refusal is not reported as missing | Đúng kết quả assertions | PASS |
| TC-532 | `tests.test_email_verification.MailboxProbeTests.test_probe_can_be_skipped` — probe can be skipped | Đúng kết quả assertions | PASS |
| TC-533 | `tests.test_llm_client.ChatTests.test_504_twice_is_a_timeout` — 504 twice is a timeout | Đúng kết quả assertions | PASS |
| TC-534 | `tests.test_llm_client.ChatTests.test_each_error_kind_has_its_message` — each error kind has its message | Đúng kết quả assertions | PASS |
| TC-535 | `tests.test_llm_client.ChatTests.test_empty_content_is_an_error` — empty content is an error | Đúng kết quả assertions | PASS |
| TC-536 | `tests.test_llm_client.ChatTests.test_gives_up_after_one_retry` — gives up after one retry | Đúng kết quả assertions | PASS |
| TC-537 | `tests.test_llm_client.ChatTests.test_missing_usage_counts_as_zero` — missing usage counts as zero | Đúng kết quả assertions | PASS |
| TC-538 | `tests.test_llm_client.ChatTests.test_no_retry_on_client_errors_and_connection_problems` — no retry on client errors and connection problems | Đúng kết quả assertions | PASS |
| TC-539 | `tests.test_llm_client.ChatTests.test_retries_once_on_500_and_504` — retries once on 500 and 504 | Đúng kết quả assertions | PASS |
| TC-540 | `tests.test_llm_client.ChatTests.test_stream_is_never_requested` — stream is never requested | Đúng kết quả assertions | PASS |
| TC-541 | `tests.test_llm_client.ChatTests.test_success_is_parsed` — success is parsed | Đúng kết quả assertions | PASS |
| TC-542 | `tests.test_llm_client.HealthTests.test_bad_answers_are_not_ok` — bad answers are not ok | Đúng kết quả assertions | PASS |
| TC-543 | `tests.test_llm_client.HealthTests.test_ok` — ok | Đúng kết quả assertions | PASS |
| TC-544 | `tests.test_llm_client.HealthTests.test_refused` — refused | Đúng kết quả assertions | PASS |
| TC-545 | `tests.test_llm_client.HealthTests.test_root_strips_v1` — root strips v1 | Đúng kết quả assertions | PASS |
| TC-546 | `tests.test_llm_integration.ClaudeServerIntegrationTests.test_one_short_vietnamese_message` — one short vietnamese message | claude-server không chạy ở http://localhost:3100 | SKIP |
| TC-547 | `tests.test_llm_views.ApiChatTests.test_errors_map_to_status_and_vietnamese_message` — errors map to status and vietnamese message | Đúng kết quả assertions | PASS |
| TC-548 | `tests.test_llm_views.ApiChatTests.test_failed_turn_is_not_stored_and_down_server_is_skipped` — failed turn is not stored and down server is skipped | Đúng kết quả assertions | PASS |
| TC-549 | `tests.test_llm_views.ApiChatTests.test_get_is_not_allowed_and_input_is_validated` — get is not allowed and input is validated | Đúng kết quả assertions | PASS |
| TC-550 | `tests.test_llm_views.ApiChatTests.test_history_is_bound_to_the_caller` — history is bound to the caller | Đúng kết quả assertions | PASS |
| TC-551 | `tests.test_llm_views.ApiChatTests.test_rate_limit` — rate limit | Đúng kết quả assertions | PASS |
| TC-552 | `tests.test_llm_views.ApiChatTests.test_reply_usage_and_history` — reply usage and history | Đúng kết quả assertions | PASS |
| TC-553 | `tests.test_llm_views.ApiChatTests.test_rules_mode_answers_with_facts` — rules mode answers with facts | Đúng kết quả assertions | PASS |
| TC-554 | `tests.test_llm_views.ApiChatTests.test_success_clears_login_memo` — success clears login memo | Đúng kết quả assertions | PASS |
| TC-555 | `tests.test_llm_views.ApiHealthTests.test_local_ok_and_down` — local ok and down | Đúng kết quả assertions | PASS |
| TC-556 | `tests.test_llm_views.ApiHealthTests.test_rules_mode` — rules mode | Đúng kết quả assertions | PASS |
| TC-557 | `tests.test_llm_views.ApiHealthTests.test_up_but_not_logged_in_stays_down` — up but not logged in stays down | Đúng kết quả assertions | PASS |

Các test đồng thời dùng các kết nối MySQL độc lập và barrier; chạy hai yêu cầu thật song song, không chỉ kiểm tra tuần tự.

Kiểm thử trình duyệt được ghi riêng trong `UI_TEST_RESULTS.json` và `E2E_RESULTS.json`. Không gán PASS cho kịch bản chưa thực thi.