# Thiết kế cơ sở dữ liệu thực tế

39 model nghiệp vụ; các bảng M2M tự sinh bổ sung. Engine MySQL 8/InnoDB, utf8mb4.

Các bảng user và giao dịch dùng khóa ngoại; dữ liệu quan trọng được bảo toàn bằng PROTECT. Tiền dùng Decimal(12,0) cho VND. Timestamps có timezone. Migrations nằm trong mỗi app và đã thực thi.

Giỏ/topping và order snapshot được tách: đổi giá món không thay đổi đơn đã đặt. Booking lưu current_quote và toàn bộ các phiên bản Quote.

Customer profile được gộp vào Custom User; thành phần và dị ứng là text khai báo trong Dish; topping là một danh sách DishOption. DeliveryAssignment + OrderHistory lưu người giao và tiến độ, không cần nhân đôi bảng delivery status.

## accounts.User — `accounts_user`

| Cột | Kiểu | Null | Quan hệ / ràng buộc |
|---|---|---|---|
| id | BigAutoField | False | PK, UNIQUE |
| password | CharField | False |  |
| last_login | DateTimeField | True |  |
| is_superuser | BooleanField | False |  |
| username | CharField | False | UNIQUE |
| first_name | CharField | False |  |
| last_name | CharField | False |  |
| is_staff | BooleanField | False |  |
| is_active | BooleanField | False |  |
| date_joined | DateTimeField | False |  |
| email | CharField | False | UNIQUE |
| phone | CharField | False | UNIQUE |
| full_name | CharField | False |  |
| avatar | FileField | False |  |
| role | CharField | False | INDEX |
| approval | CharField | False |  |
| updated_at | DateTimeField | False |  |
| groups | ManyToMany | — | → auth.Group; bảng `accounts_user_groups` |
| user_permissions | ManyToMany | — | → auth.Permission; bảng `accounts_user_user_permissions` |

## accounts.Address — `accounts_address`

| Cột | Kiểu | Null | Quan hệ / ràng buộc |
|---|---|---|---|
| id | BigAutoField | False | PK, UNIQUE |
| user | ForeignKey | False | → accounts.User, INDEX |
| label | CharField | False |  |
| recipient | CharField | False |  |
| phone | CharField | False |  |
| street | CharField | False |  |
| district | CharField | False |  |
| latitude | DecimalField | False |  |
| longitude | DecimalField | False |  |
| is_default | BooleanField | False |  |

## accounts.Preference — `accounts_preference`

| Cột | Kiểu | Null | Quan hệ / ràng buộc |
|---|---|---|---|
| id | BigAutoField | False | PK, UNIQUE |
| user | OneToOneField | False | → accounts.User, UNIQUE, INDEX |
| taste | CharField | False |  |
| avoid | CharField | False |  |
| vegetarian | BooleanField | False |  |
| budget | DecimalField | False |  |
| categories | ManyToMany | — | → catalog.Category; bảng `accounts_preference_categories` |

## accounts.PartnerApplication — `accounts_partnerapplication`

| Cột | Kiểu | Null | Quan hệ / ràng buộc |
|---|---|---|---|
| id | BigAutoField | False | PK, UNIQUE |
| user | OneToOneField | False | → accounts.User, UNIQUE, INDEX |
| introduction | TextField | False |  |
| created_at | DateTimeField | False |  |
| reviewed_by | ForeignKey | True | → accounts.User, INDEX |
| reviewed_at | DateTimeField | True |  |
| note | TextField | False |  |

## accounts.AuditLog — `accounts_auditlog`

| Cột | Kiểu | Null | Quan hệ / ràng buộc |
|---|---|---|---|
| id | BigAutoField | False | PK, UNIQUE |
| actor | ForeignKey | True | → accounts.User, INDEX |
| action | CharField | False |  |
| object_type | CharField | False |  |
| object_id | CharField | False |  |
| detail | JSONField | False |  |
| created_at | DateTimeField | False | INDEX |

## catalog.Category — `catalog_category`

| Cột | Kiểu | Null | Quan hệ / ràng buộc |
|---|---|---|---|
| id | BigAutoField | False | PK, UNIQUE |
| name | CharField | False | UNIQUE |
| slug | SlugField | False | UNIQUE, INDEX |
| description | TextField | False |  |
| image | CharField | False |  |
| emoji | CharField | False |  |

## catalog.Restaurant — `catalog_restaurant`

| Cột | Kiểu | Null | Quan hệ / ràng buộc |
|---|---|---|---|
| id | BigAutoField | False | PK, UNIQUE |
| owner | ForeignKey | False | → accounts.User, INDEX |
| name | CharField | False | INDEX |
| slug | SlugField | False | UNIQUE, INDEX |
| description | TextField | False |  |
| address | CharField | False |  |
| district | CharField | False | INDEX |
| phone | CharField | False |  |
| image | CharField | False |  |
| logo | FileField | False |  |
| banner | FileField | False |  |
| cuisine | CharField | False |  |
| latitude | DecimalField | False |  |
| longitude | DecimalField | False |  |
| accepting_orders | BooleanField | False |  |
| approved | BooleanField | False |  |
| service_radius | PositiveIntegerField | False |  |
| created_at | DateTimeField | False |  |

## catalog.OpeningHour — `catalog_openinghour`

| Cột | Kiểu | Null | Quan hệ / ràng buộc |
|---|---|---|---|
| id | BigAutoField | False | PK, UNIQUE |
| restaurant | ForeignKey | False | → catalog.Restaurant, INDEX |
| weekday | PositiveSmallIntegerField | False |  |
| opens | TimeField | False |  |
| closes | TimeField | False |  |

Ràng buộc: `unique_restaurant_day`, `valid_opening_hours`.

## catalog.Dish — `catalog_dish`

| Cột | Kiểu | Null | Quan hệ / ràng buộc |
|---|---|---|---|
| id | BigAutoField | False | PK, UNIQUE |
| restaurant | ForeignKey | False | → catalog.Restaurant, INDEX |
| category | ForeignKey | False | → catalog.Category, INDEX |
| name | CharField | False | INDEX |
| slug | SlugField | False | UNIQUE, INDEX |
| description | TextField | False |  |
| price | DecimalField | False |  |
| original_price | DecimalField | True |  |
| image | CharField | False |  |
| photo | FileField | False |  |
| ingredients | TextField | False |  |
| allergens | CharField | False |  |
| ingredients_complete | BooleanField | False |  |
| taste | CharField | False |  |
| vegetarian | BooleanField | False |  |
| calories | PositiveIntegerField | True |  |
| meal | CharField | False |  |
| prep_minutes | PositiveIntegerField | False |  |
| stock | PositiveIntegerField | False |  |
| available | BooleanField | False | INDEX |
| created_at | DateTimeField | False |  |

Ràng buộc: `dish_nonnegative_price`.

## catalog.DishOption — `catalog_dishoption`

| Cột | Kiểu | Null | Quan hệ / ràng buộc |
|---|---|---|---|
| id | BigAutoField | False | PK, UNIQUE |
| dish | ForeignKey | False | → catalog.Dish, INDEX |
| name | CharField | False |  |
| price | DecimalField | False |  |
| available | BooleanField | False |  |

## catalog.Favorite — `catalog_favorite`

| Cột | Kiểu | Null | Quan hệ / ràng buộc |
|---|---|---|---|
| id | BigAutoField | False | PK, UNIQUE |
| user | ForeignKey | False | → accounts.User, INDEX |
| dish | ForeignKey | False | → catalog.Dish, INDEX |
| created_at | DateTimeField | False |  |

Ràng buộc: `unique_favorite`.

## commerce.Cart — `commerce_cart`

| Cột | Kiểu | Null | Quan hệ / ràng buộc |
|---|---|---|---|
| id | BigAutoField | False | PK, UNIQUE |
| user | OneToOneField | False | → accounts.User, UNIQUE, INDEX |
| updated_at | DateTimeField | False |  |

## commerce.CartItem — `commerce_cartitem`

| Cột | Kiểu | Null | Quan hệ / ràng buộc |
|---|---|---|---|
| id | BigAutoField | False | PK, UNIQUE |
| cart | ForeignKey | False | → commerce.Cart, INDEX |
| dish | ForeignKey | False | → catalog.Dish, INDEX |
| quantity | PositiveIntegerField | False |  |
| note | CharField | False |  |
| options | ManyToMany | — | → catalog.DishOption; bảng `commerce_cartitem_options` |

Ràng buộc: `valid_cart_quantity`.

## commerce.Voucher — `commerce_voucher`

| Cột | Kiểu | Null | Quan hệ / ràng buộc |
|---|---|---|---|
| id | BigAutoField | False | PK, UNIQUE |
| code | CharField | False | UNIQUE |
| name | CharField | False |  |
| description | TextField | False |  |
| kind | CharField | False |  |
| value | DecimalField | False |  |
| max_discount | DecimalField | False |  |
| min_order | DecimalField | False |  |
| starts_at | DateTimeField | False |  |
| ends_at | DateTimeField | False |  |
| usage_limit | PositiveIntegerField | False |  |
| per_user_limit | PositiveIntegerField | False |  |
| new_customer_only | BooleanField | False |  |
| restaurant | ForeignKey | True | → catalog.Restaurant, INDEX |
| active | BooleanField | False |  |

## commerce.Order — `commerce_order`

| Cột | Kiểu | Null | Quan hệ / ràng buộc |
|---|---|---|---|
| id | BigAutoField | False | PK, UNIQUE |
| code | CharField | False | UNIQUE |
| customer | ForeignKey | False | → accounts.User, INDEX |
| restaurant | ForeignKey | False | → catalog.Restaurant, INDEX |
| shipper | ForeignKey | True | → accounts.User, INDEX |
| recipient | CharField | False |  |
| phone | CharField | False |  |
| address | CharField | False |  |
| district | CharField | False |  |
| latitude | DecimalField | False |  |
| longitude | DecimalField | False |  |
| note | TextField | False |  |
| status | CharField | False | INDEX |
| subtotal | DecimalField | False |  |
| delivery_fee | DecimalField | False |  |
| discount | DecimalField | False |  |
| total | DecimalField | False |  |
| voucher | ForeignKey | True | → commerce.Voucher, INDEX |
| checkout_token | UUIDField | False | UNIQUE |
| created_at | DateTimeField | False | INDEX |
| updated_at | DateTimeField | False |  |

Ràng buộc: `order_nonnegative_total`.

## commerce.OrderItem — `commerce_orderitem`

| Cột | Kiểu | Null | Quan hệ / ràng buộc |
|---|---|---|---|
| id | BigAutoField | False | PK, UNIQUE |
| order | ForeignKey | False | → commerce.Order, INDEX |
| dish | ForeignKey | False | → catalog.Dish, INDEX |
| name | CharField | False |  |
| unit_price | DecimalField | False |  |
| quantity | PositiveIntegerField | False |  |
| options_snapshot | JSONField | False |  |
| note | CharField | False |  |

## commerce.OrderHistory — `commerce_orderhistory`

| Cột | Kiểu | Null | Quan hệ / ràng buộc |
|---|---|---|---|
| id | BigAutoField | False | PK, UNIQUE |
| order | ForeignKey | False | → commerce.Order, INDEX |
| status | CharField | False |  |
| actor | ForeignKey | True | → accounts.User, INDEX |
| note | CharField | False |  |
| created_at | DateTimeField | False |  |

## commerce.Payment — `commerce_payment`

| Cột | Kiểu | Null | Quan hệ / ràng buộc |
|---|---|---|---|
| id | BigAutoField | False | PK, UNIQUE |
| order | OneToOneField | False | → commerce.Order, UNIQUE, INDEX |
| reference | UUIDField | False | UNIQUE |
| method | CharField | False |  |
| amount | DecimalField | False |  |
| status | CharField | False |  |
| updated_at | DateTimeField | False |  |

## commerce.PaymentEvent — `commerce_paymentevent`

| Cột | Kiểu | Null | Quan hệ / ràng buộc |
|---|---|---|---|
| id | BigAutoField | False | PK, UNIQUE |
| payment | ForeignKey | False | → commerce.Payment, INDEX |
| status | CharField | False |  |
| actor | ForeignKey | True | → accounts.User, INDEX |
| created_at | DateTimeField | False |  |

## commerce.VoucherUsage — `commerce_voucherusage`

| Cột | Kiểu | Null | Quan hệ / ràng buộc |
|---|---|---|---|
| id | BigAutoField | False | PK, UNIQUE |
| voucher | ForeignKey | False | → commerce.Voucher, INDEX |
| user | ForeignKey | False | → accounts.User, INDEX |
| order | OneToOneField | False | → commerce.Order, UNIQUE, INDEX |
| created_at | DateTimeField | False |  |

## commerce.DeliveryProfile — `commerce_deliveryprofile`

| Cột | Kiểu | Null | Quan hệ / ràng buộc |
|---|---|---|---|
| id | BigAutoField | False | PK, UNIQUE |
| user | OneToOneField | False | → accounts.User, UNIQUE, INDEX |
| available | BooleanField | False |  |
| district | CharField | False |  |
| vehicle | CharField | False |  |

## commerce.DeliveryAssignment — `commerce_deliveryassignment`

| Cột | Kiểu | Null | Quan hệ / ràng buộc |
|---|---|---|---|
| id | BigAutoField | False | PK, UNIQUE |
| order | OneToOneField | False | → commerce.Order, UNIQUE, INDEX |
| shipper | ForeignKey | False | → accounts.User, INDEX |
| arrived_at | DateTimeField | True |  |
| assigned_at | DateTimeField | False |  |
| delivered_at | DateTimeField | True |  |
| income | DecimalField | False |  |

## chefs.Chef — `chefs_chef`

| Cột | Kiểu | Null | Quan hệ / ràng buộc |
|---|---|---|---|
| id | BigAutoField | False | PK, UNIQUE |
| user | OneToOneField | False | → accounts.User, UNIQUE, INDEX |
| name | CharField | False |  |
| slug | SlugField | False | UNIQUE, INDEX |
| image | CharField | False |  |
| photo | FileField | False |  |
| bio | TextField | False |  |
| specialty | CharField | False |  |
| years | PositiveIntegerField | False |  |
| districts | CharField | False |  |
| base_price | DecimalField | False |  |
| accepting | BooleanField | False |  |
| approved | BooleanField | False |  |
| signature_dishes | ManyToMany | — | → catalog.Dish; bảng `chefs_chef_signature_dishes` |

## chefs.ServicePackage — `chefs_servicepackage`

| Cột | Kiểu | Null | Quan hệ / ràng buộc |
|---|---|---|---|
| id | BigAutoField | False | PK, UNIQUE |
| chef | ForeignKey | False | → chefs.Chef, INDEX |
| name | CharField | False |  |
| description | TextField | False |  |
| min_people | PositiveIntegerField | False |  |
| max_people | PositiveIntegerField | False |  |
| duration_hours | PositiveIntegerField | False |  |
| price | DecimalField | False |  |
| active | BooleanField | False |  |

Ràng buộc: `unique_chef_package`, `valid_package_people`.

## chefs.Availability — `chefs_availability`

| Cột | Kiểu | Null | Quan hệ / ràng buộc |
|---|---|---|---|
| id | BigAutoField | False | PK, UNIQUE |
| chef | ForeignKey | False | → chefs.Chef, INDEX |
| weekday | PositiveIntegerField | False |  |
| starts | TimeField | False |  |
| ends | TimeField | False |  |

Ràng buộc: `unique_chef_day`, `valid_chef_hours`.

## chefs.DayOff — `chefs_dayoff`

| Cột | Kiểu | Null | Quan hệ / ràng buộc |
|---|---|---|---|
| id | BigAutoField | False | PK, UNIQUE |
| chef | ForeignKey | False | → chefs.Chef, INDEX |
| date | DateField | False |  |
| note | CharField | False |  |

Ràng buộc: `unique_chef_day_off`.

## chefs.Booking — `chefs_booking`

| Cột | Kiểu | Null | Quan hệ / ràng buộc |
|---|---|---|---|
| id | BigAutoField | False | PK, UNIQUE |
| code | CharField | False | UNIQUE |
| customer | ForeignKey | False | → accounts.User, INDEX |
| chef | ForeignKey | False | → chefs.Chef, INDEX |
| package | ForeignKey | False | → chefs.ServicePackage, INDEX |
| package_name | CharField | False |  |
| starts_at | DateTimeField | False | INDEX |
| ends_at | DateTimeField | False |  |
| people | PositiveIntegerField | False |  |
| event | CharField | False |  |
| address | CharField | False |  |
| district | CharField | False |  |
| phone | CharField | False |  |
| budget | DecimalField | False |  |
| ingredients_by_chef | BooleanField | False |  |
| ingredients_available | TextField | False |  |
| avoid | CharField | False |  |
| requirements | TextField | False |  |
| status | CharField | False | INDEX |
| total | DecimalField | False |  |
| current_quote | ForeignKey | True | → chefs.Quote, INDEX |
| created_at | DateTimeField | False | INDEX |

Ràng buộc: `valid_booking_interval`.

## chefs.Quote — `chefs_quote`

| Cột | Kiểu | Null | Quan hệ / ràng buộc |
|---|---|---|---|
| id | BigAutoField | False | PK, UNIQUE |
| booking | ForeignKey | False | → chefs.Booking, INDEX |
| version | PositiveIntegerField | False |  |
| labor | DecimalField | False |  |
| ingredients | DecimalField | False |  |
| travel | DecimalField | False |  |
| surcharge | DecimalField | False |  |
| discount | DecimalField | False |  |
| total | DecimalField | False |  |
| note | TextField | False |  |
| created_at | DateTimeField | False |  |

Ràng buộc: `unique_quote_version`.

## chefs.BookingHistory — `chefs_bookinghistory`

| Cột | Kiểu | Null | Quan hệ / ràng buộc |
|---|---|---|---|
| id | BigAutoField | False | PK, UNIQUE |
| booking | ForeignKey | False | → chefs.Booking, INDEX |
| status | CharField | False |  |
| actor | ForeignKey | True | → accounts.User, INDEX |
| note | TextField | False |  |
| created_at | DateTimeField | False |  |

## chefs.BookingMenuItem — `chefs_bookingmenuitem`

| Cột | Kiểu | Null | Quan hệ / ràng buộc |
|---|---|---|---|
| id | BigAutoField | False | PK, UNIQUE |
| booking | ForeignKey | False | → chefs.Booking, INDEX |
| dish | ForeignKey | False | → catalog.Dish, INDEX |
| name | CharField | False |  |
| estimated_cost | DecimalField | False |  |

## intelligence.RecommendationQuery — `intelligence_recommendationquery`

| Cột | Kiểu | Null | Quan hệ / ràng buộc |
|---|---|---|---|
| id | BigAutoField | False | PK, UNIQUE |
| user | ForeignKey | True | → accounts.User, INDEX |
| criteria | JSONField | False |  |
| created_at | DateTimeField | False |  |

## intelligence.RecommendationResult — `intelligence_recommendationresult`

| Cột | Kiểu | Null | Quan hệ / ràng buộc |
|---|---|---|---|
| id | BigAutoField | False | PK, UNIQUE |
| query | ForeignKey | False | → intelligence.RecommendationQuery, INDEX |
| dish | ForeignKey | False | → catalog.Dish, INDEX |
| score | DecimalField | False |  |
| components | JSONField | False |  |
| reasons | JSONField | False |  |
| warning | CharField | False |  |

## intelligence.RecommendationFeedback — `intelligence_recommendationfeedback`

| Cột | Kiểu | Null | Quan hệ / ràng buộc |
|---|---|---|---|
| id | BigAutoField | False | PK, UNIQUE |
| user | ForeignKey | False | → accounts.User, INDEX |
| result | ForeignKey | False | → intelligence.RecommendationResult, INDEX |
| liked | BooleanField | False |  |
| created_at | DateTimeField | False |  |

Ràng buộc: `unique_recommendation_feedback`.

## intelligence.Interaction — `intelligence_interaction`

| Cột | Kiểu | Null | Quan hệ / ràng buộc |
|---|---|---|---|
| id | BigAutoField | False | PK, UNIQUE |
| user | ForeignKey | False | → accounts.User, INDEX |
| dish | ForeignKey | False | → catalog.Dish, INDEX |
| kind | CharField | False |  |
| created_at | DateTimeField | False | INDEX |

## core.Notification — `core_notification`

| Cột | Kiểu | Null | Quan hệ / ràng buộc |
|---|---|---|---|
| id | BigAutoField | False | PK, UNIQUE |
| user | ForeignKey | False | → accounts.User, INDEX |
| title | CharField | False |  |
| body | TextField | False |  |
| link | CharField | False |  |
| read | BooleanField | False |  |
| created_at | DateTimeField | False | INDEX |

## core.Review — `core_review`

| Cột | Kiểu | Null | Quan hệ / ràng buộc |
|---|---|---|---|
| id | BigAutoField | False | PK, UNIQUE |
| user | ForeignKey | False | → accounts.User, INDEX |
| order | OneToOneField | True | → commerce.Order, UNIQUE, INDEX |
| booking | OneToOneField | True | → chefs.Booking, UNIQUE, INDEX |
| stars | PositiveIntegerField | False |  |
| content | TextField | False |  |
| image | FileField | False |  |
| visible | BooleanField | False |  |
| created_at | DateTimeField | False |  |

Ràng buộc: `review_stars_range`, `review_one_transaction`.

## core.Complaint — `core_complaint`

| Cột | Kiểu | Null | Quan hệ / ràng buộc |
|---|---|---|---|
| id | BigAutoField | False | PK, UNIQUE |
| user | ForeignKey | False | → accounts.User, INDEX |
| order | ForeignKey | True | → commerce.Order, INDEX |
| booking | ForeignKey | True | → chefs.Booking, INDEX |
| kind | CharField | False |  |
| content | TextField | False |  |
| image | FileField | False |  |
| status | CharField | False |  |
| response | TextField | False |  |
| created_at | DateTimeField | False |  |
| resolved_at | DateTimeField | True |  |

## core.Banner — `core_banner`

| Cột | Kiểu | Null | Quan hệ / ràng buộc |
|---|---|---|---|
| id | BigAutoField | False | PK, UNIQUE |
| title | CharField | False |  |
| subtitle | CharField | False |  |
| image | CharField | False |  |
| link | CharField | False |  |
| color | CharField | False |  |
| active | BooleanField | False |  |
| position | PositiveIntegerField | False |  |

## core.SystemSetting — `core_systemsetting`

| Cột | Kiểu | Null | Quan hệ / ràng buộc |
|---|---|---|---|
| id | BigAutoField | False | PK, UNIQUE |
| key | CharField | False | UNIQUE |
| value | CharField | False |  |
| description | CharField | False |  |
