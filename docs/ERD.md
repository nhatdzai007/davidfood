# ERD sinh từ Django models

```mermaid
erDiagram
    accounts_User {
        BigAutoField id
        CharField password
        DateTimeField last_login
        BooleanField is_superuser
        CharField username
        CharField first_name
        CharField last_name
        BooleanField is_staff
        BooleanField is_active
        DateTimeField date_joined
        CharField email
        CharField phone
        CharField full_name
        FileField avatar
        CharField role
        CharField approval
        DateTimeField updated_at
    }
    accounts_Address {
        BigAutoField id
        ForeignKey user
        CharField label
        CharField recipient
        CharField phone
        CharField street
        CharField district
        DecimalField latitude
        DecimalField longitude
        BooleanField is_default
    }
    accounts_User ||--o{ accounts_Address : "user"
    accounts_Preference {
        BigAutoField id
        OneToOneField user
        CharField taste
        CharField avoid
        BooleanField vegetarian
        DecimalField budget
    }
    accounts_User ||--o| accounts_Preference : "user"
    accounts_Preference }o--o{ catalog_Category : "categories"
    accounts_PartnerApplication {
        BigAutoField id
        OneToOneField user
        TextField introduction
        DateTimeField created_at
        ForeignKey reviewed_by
        DateTimeField reviewed_at
        TextField note
    }
    accounts_User ||--o| accounts_PartnerApplication : "user"
    accounts_User |o--o{ accounts_PartnerApplication : "reviewed_by"
    accounts_AuditLog {
        BigAutoField id
        ForeignKey actor
        CharField action
        CharField object_type
        CharField object_id
        JSONField detail
        DateTimeField created_at
    }
    accounts_User |o--o{ accounts_AuditLog : "actor"
    catalog_Category {
        BigAutoField id
        CharField name
        SlugField slug
        TextField description
        CharField image
        CharField emoji
    }
    catalog_Restaurant {
        BigAutoField id
        ForeignKey owner
        CharField name
        SlugField slug
        TextField description
        CharField address
        CharField district
        CharField phone
        CharField image
        FileField logo
        FileField banner
        CharField cuisine
        DecimalField latitude
        DecimalField longitude
        BooleanField accepting_orders
        BooleanField approved
        PositiveIntegerField service_radius
        DateTimeField created_at
    }
    accounts_User ||--o{ catalog_Restaurant : "owner"
    catalog_OpeningHour {
        BigAutoField id
        ForeignKey restaurant
        PositiveSmallIntegerField weekday
        TimeField opens
        TimeField closes
    }
    catalog_Restaurant ||--o{ catalog_OpeningHour : "restaurant"
    catalog_Dish {
        BigAutoField id
        ForeignKey restaurant
        ForeignKey category
        CharField name
        SlugField slug
        TextField description
        DecimalField price
        DecimalField original_price
        CharField image
        FileField photo
        TextField ingredients
        CharField allergens
        BooleanField ingredients_complete
        CharField taste
        BooleanField vegetarian
        PositiveIntegerField calories
        CharField meal
        PositiveIntegerField prep_minutes
        PositiveIntegerField stock
        BooleanField available
        DateTimeField created_at
    }
    catalog_Restaurant ||--o{ catalog_Dish : "restaurant"
    catalog_Category ||--o{ catalog_Dish : "category"
    catalog_DishOption {
        BigAutoField id
        ForeignKey dish
        CharField name
        DecimalField price
        BooleanField available
    }
    catalog_Dish ||--o{ catalog_DishOption : "dish"
    catalog_Favorite {
        BigAutoField id
        ForeignKey user
        ForeignKey dish
        DateTimeField created_at
    }
    accounts_User ||--o{ catalog_Favorite : "user"
    catalog_Dish ||--o{ catalog_Favorite : "dish"
    commerce_Cart {
        BigAutoField id
        OneToOneField user
        DateTimeField updated_at
    }
    accounts_User ||--o| commerce_Cart : "user"
    commerce_CartItem {
        BigAutoField id
        ForeignKey cart
        ForeignKey dish
        PositiveIntegerField quantity
        CharField note
    }
    commerce_Cart ||--o{ commerce_CartItem : "cart"
    catalog_Dish ||--o{ commerce_CartItem : "dish"
    commerce_CartItem }o--o{ catalog_DishOption : "options"
    commerce_Voucher {
        BigAutoField id
        CharField code
        CharField name
        TextField description
        CharField kind
        DecimalField value
        DecimalField max_discount
        DecimalField min_order
        DateTimeField starts_at
        DateTimeField ends_at
        PositiveIntegerField usage_limit
        PositiveIntegerField per_user_limit
        BooleanField new_customer_only
        ForeignKey restaurant
        BooleanField active
    }
    catalog_Restaurant |o--o{ commerce_Voucher : "restaurant"
    commerce_Order {
        BigAutoField id
        CharField code
        ForeignKey customer
        ForeignKey restaurant
        ForeignKey shipper
        CharField recipient
        CharField phone
        CharField address
        CharField district
        DecimalField latitude
        DecimalField longitude
        TextField note
        CharField status
        DecimalField subtotal
        DecimalField delivery_fee
        DecimalField discount
        DecimalField total
        ForeignKey voucher
        UUIDField checkout_token
        DateTimeField created_at
        DateTimeField updated_at
    }
    accounts_User ||--o{ commerce_Order : "customer"
    catalog_Restaurant ||--o{ commerce_Order : "restaurant"
    accounts_User |o--o{ commerce_Order : "shipper"
    commerce_Voucher |o--o{ commerce_Order : "voucher"
    commerce_OrderItem {
        BigAutoField id
        ForeignKey order
        ForeignKey dish
        CharField name
        DecimalField unit_price
        PositiveIntegerField quantity
        JSONField options_snapshot
        CharField note
    }
    commerce_Order ||--o{ commerce_OrderItem : "order"
    catalog_Dish ||--o{ commerce_OrderItem : "dish"
    commerce_OrderHistory {
        BigAutoField id
        ForeignKey order
        CharField status
        ForeignKey actor
        CharField note
        DateTimeField created_at
    }
    commerce_Order ||--o{ commerce_OrderHistory : "order"
    accounts_User |o--o{ commerce_OrderHistory : "actor"
    commerce_Payment {
        BigAutoField id
        OneToOneField order
        UUIDField reference
        CharField method
        DecimalField amount
        CharField status
        DateTimeField updated_at
    }
    commerce_Order ||--o| commerce_Payment : "order"
    commerce_PaymentEvent {
        BigAutoField id
        ForeignKey payment
        CharField status
        ForeignKey actor
        DateTimeField created_at
    }
    commerce_Payment ||--o{ commerce_PaymentEvent : "payment"
    accounts_User |o--o{ commerce_PaymentEvent : "actor"
    commerce_VoucherUsage {
        BigAutoField id
        ForeignKey voucher
        ForeignKey user
        OneToOneField order
        DateTimeField created_at
    }
    commerce_Voucher ||--o{ commerce_VoucherUsage : "voucher"
    accounts_User ||--o{ commerce_VoucherUsage : "user"
    commerce_Order ||--o| commerce_VoucherUsage : "order"
    commerce_DeliveryProfile {
        BigAutoField id
        OneToOneField user
        BooleanField available
        CharField district
        CharField vehicle
    }
    accounts_User ||--o| commerce_DeliveryProfile : "user"
    commerce_DeliveryAssignment {
        BigAutoField id
        OneToOneField order
        ForeignKey shipper
        DateTimeField arrived_at
        DateTimeField assigned_at
        DateTimeField delivered_at
        DecimalField income
    }
    commerce_Order ||--o| commerce_DeliveryAssignment : "order"
    accounts_User ||--o{ commerce_DeliveryAssignment : "shipper"
    chefs_Chef {
        BigAutoField id
        OneToOneField user
        CharField name
        SlugField slug
        CharField image
        FileField photo
        TextField bio
        CharField specialty
        PositiveIntegerField years
        CharField districts
        DecimalField base_price
        BooleanField accepting
        BooleanField approved
    }
    accounts_User ||--o| chefs_Chef : "user"
    chefs_Chef }o--o{ catalog_Dish : "signature_dishes"
    chefs_ServicePackage {
        BigAutoField id
        ForeignKey chef
        CharField name
        TextField description
        PositiveIntegerField min_people
        PositiveIntegerField max_people
        PositiveIntegerField duration_hours
        DecimalField price
        BooleanField active
    }
    chefs_Chef ||--o{ chefs_ServicePackage : "chef"
    chefs_Availability {
        BigAutoField id
        ForeignKey chef
        PositiveIntegerField weekday
        TimeField starts
        TimeField ends
    }
    chefs_Chef ||--o{ chefs_Availability : "chef"
    chefs_DayOff {
        BigAutoField id
        ForeignKey chef
        DateField date
        CharField note
    }
    chefs_Chef ||--o{ chefs_DayOff : "chef"
    chefs_Booking {
        BigAutoField id
        CharField code
        ForeignKey customer
        ForeignKey chef
        ForeignKey package
        CharField package_name
        DateTimeField starts_at
        DateTimeField ends_at
        PositiveIntegerField people
        CharField event
        CharField address
        CharField district
        CharField phone
        DecimalField budget
        BooleanField ingredients_by_chef
        TextField ingredients_available
        CharField avoid
        TextField requirements
        CharField status
        DecimalField total
        ForeignKey current_quote
        DateTimeField created_at
    }
    accounts_User ||--o{ chefs_Booking : "customer"
    chefs_Chef ||--o{ chefs_Booking : "chef"
    chefs_ServicePackage ||--o{ chefs_Booking : "package"
    chefs_Quote |o--o{ chefs_Booking : "current_quote"
    chefs_Quote {
        BigAutoField id
        ForeignKey booking
        PositiveIntegerField version
        DecimalField labor
        DecimalField ingredients
        DecimalField travel
        DecimalField surcharge
        DecimalField discount
        DecimalField total
        TextField note
        DateTimeField created_at
    }
    chefs_Booking ||--o{ chefs_Quote : "booking"
    chefs_BookingHistory {
        BigAutoField id
        ForeignKey booking
        CharField status
        ForeignKey actor
        TextField note
        DateTimeField created_at
    }
    chefs_Booking ||--o{ chefs_BookingHistory : "booking"
    accounts_User |o--o{ chefs_BookingHistory : "actor"
    chefs_BookingMenuItem {
        BigAutoField id
        ForeignKey booking
        ForeignKey dish
        CharField name
        DecimalField estimated_cost
    }
    chefs_Booking ||--o{ chefs_BookingMenuItem : "booking"
    catalog_Dish ||--o{ chefs_BookingMenuItem : "dish"
    intelligence_RecommendationQuery {
        BigAutoField id
        ForeignKey user
        JSONField criteria
        DateTimeField created_at
    }
    accounts_User |o--o{ intelligence_RecommendationQuery : "user"
    intelligence_RecommendationResult {
        BigAutoField id
        ForeignKey query
        ForeignKey dish
        DecimalField score
        JSONField components
        JSONField reasons
        CharField warning
    }
    intelligence_RecommendationQuery ||--o{ intelligence_RecommendationResult : "query"
    catalog_Dish ||--o{ intelligence_RecommendationResult : "dish"
    intelligence_RecommendationFeedback {
        BigAutoField id
        ForeignKey user
        ForeignKey result
        BooleanField liked
        DateTimeField created_at
    }
    accounts_User ||--o{ intelligence_RecommendationFeedback : "user"
    intelligence_RecommendationResult ||--o{ intelligence_RecommendationFeedback : "result"
    intelligence_Interaction {
        BigAutoField id
        ForeignKey user
        ForeignKey dish
        CharField kind
        DateTimeField created_at
    }
    accounts_User ||--o{ intelligence_Interaction : "user"
    catalog_Dish ||--o{ intelligence_Interaction : "dish"
    core_Notification {
        BigAutoField id
        ForeignKey user
        CharField title
        TextField body
        CharField link
        BooleanField read
        DateTimeField created_at
    }
    accounts_User ||--o{ core_Notification : "user"
    core_Review {
        BigAutoField id
        ForeignKey user
        OneToOneField order
        OneToOneField booking
        PositiveIntegerField stars
        TextField content
        FileField image
        BooleanField visible
        DateTimeField created_at
    }
    accounts_User ||--o{ core_Review : "user"
    commerce_Order |o--o| core_Review : "order"
    chefs_Booking |o--o| core_Review : "booking"
    core_Complaint {
        BigAutoField id
        ForeignKey user
        ForeignKey order
        ForeignKey booking
        CharField kind
        TextField content
        FileField image
        CharField status
        TextField response
        DateTimeField created_at
        DateTimeField resolved_at
    }
    accounts_User ||--o{ core_Complaint : "user"
    commerce_Order |o--o{ core_Complaint : "order"
    chefs_Booking |o--o{ core_Complaint : "booking"
    core_Banner {
        BigAutoField id
        CharField title
        CharField subtitle
        CharField image
        CharField link
        CharField color
        BooleanField active
        PositiveIntegerField position
    }
    core_SystemSetting {
        BigAutoField id
        CharField key
        CharField value
        CharField description
    }
```

Quan hệ current_quote tạo vòng tham chiếu có chủ đích với Quote.booking. Quote cũ được PROTECT. M2M được biểu diễn trực tiếp; Django sinh bảng nối.