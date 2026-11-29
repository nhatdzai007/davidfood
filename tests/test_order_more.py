"""Order more dishes from the same restaurant: dish page section, cart page suggestions, floating cart bar."""
from apps.catalog.models import Category, Dish
from apps.catalog.selectors import more_from_restaurant
from apps.commerce.services import add_to_cart
from django.urls import reverse
from .base import BusinessCase


class OrderMoreTests(BusinessCase):
    def setUp(self):
        super().setUp()
        drinks = Category.objects.create(name='Đồ uống', slug='do-uong', emoji='🥤')
        self.drink = Dish.objects.create(restaurant=self.r, category=drinks, name='Trà đá', slug='tra-da', price=5000, description='Mát',
                                         image='/static/images/hero.jpg', ingredients='trà', ingredients_complete=True)
        Dish.objects.filter(pk=self.unknown.pk).update(available=False)
        self.client.force_login(self.customer)

    def test_selector_same_restaurant_only_and_available(self):
        picked = more_from_restaurant(self.r, [self.dish.pk], 10)
        self.assertNotIn(self.dish, picked)
        self.assertNotIn(self.unknown, picked)                       # not on sale
        self.assertTrue(all(d.restaurant_id == self.r.pk for d in picked))
        self.assertEqual(more_from_restaurant(self.r, [self.dish.pk], 10, sides_first=True)[0], self.drink)

    def test_dish_page_offers_more_from_this_restaurant(self):
        page = self.client.get(reverse('dish_detail', args=[self.dish.slug])).content.decode()
        self.assertIn('Đặt thêm món của Nhà hàng A', page)
        section = page.split('id="dat-them"')[1].split('</section>')[0]
        self.assertIn('Cơm rau', section)
        self.assertIn('data-add-cart', section)
        self.assertNotIn('Phở bò', section)                         # other restaurant
        self.assertNotIn(f'href="/mon-an/{self.dish.slug}/"', section)  # not the dish being viewed

    def test_similar_dishes_now_come_from_other_restaurants(self):
        page = self.client.get(reverse('dish_detail', args=[self.dish.slug])).content.decode()
        similar = page.split('Món cùng loại ở quán khác')[1]
        self.assertIn('Phở bò', similar)
        self.assertNotIn('Cơm đặc biệt', similar)

    def test_cart_suggests_sides_from_the_same_restaurant(self):
        add_to_cart(self.customer, self.dish.pk, 1)
        page = self.client.get(reverse('cart')).content.decode()
        self.assertIn('Gọi thêm món của Nhà hàng A', page)
        block = page.split('data-reload-on-add')[1].split('</section>')[0]
        self.assertLess(block.index('Trà đá'), block.index('Cơm rau'))   # drink offered first
        self.assertNotIn('>Cơm gà<', block)                              # already in the cart
        self.assertNotIn('Phở bò', block)

    def test_adding_a_suggestion_keeps_one_restaurant_order(self):
        add_to_cart(self.customer, self.dish.pk, 1)
        out = self.client.post(reverse('add_cart', args=[self.drink.pk]), {'quantity': 1}, HTTP_ACCEPT='application/json').json()
        self.assertTrue(out['ok'])
        self.assertEqual((out['cart']['count'], out['cart']['restaurant_slug']), (2, self.r.slug))

    def test_empty_cart_has_no_suggestions(self):
        self.assertNotIn('Gọi thêm món của', self.client.get(reverse('cart')).content.decode())
