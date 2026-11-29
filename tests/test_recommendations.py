from decimal import Decimal
from django.core.exceptions import ValidationError
from apps.intelligence.services import recommend, suggest_menu
from apps.intelligence.models import RecommendationFeedback
from .base import BusinessCase


class RecommendationTests(BusinessCase):
    def results(self, **kwargs):
        _, results = recommend(self.customer, {'budget': 100000, 'people': 1, 'distance': 10, **kwargs})
        return results

    def test_budget_hard_filter(self):
        self.assertTrue(all(r.dish.price <= 40000 for r in self.results(budget=40000)))

    def test_budget_per_person(self):
        self.assertTrue(all(r.dish.price <= 50000 for r in self.results(budget=100000, people=2)))

    def test_children_count_as_half_portion(self):
        # 1 người lớn + 2 trẻ em = 2 suất -> 50,000đ mỗi suất.
        results = self.results(budget=100000, people=1, children=2)
        self.assertTrue(all(r.dish.price <= 50000 for r in results))
        self.assertIn('1 người lớn, 2 trẻ em', results[0].reasons[0])

    def test_menu_estimate_scales_with_children(self):
        _, adults = suggest_menu(self.customer, {'budget': 10000000, 'people': 2, 'distance': 10})
        _, family = suggest_menu(self.customer, {'budget': 10000000, 'people': 1, 'children': 2, 'distance': 10})
        self.assertEqual([i['estimate'] for i in adults], [i['estimate'] for i in family])

    def test_child_portion_configurable(self):
        from apps.core.models import SystemSetting
        from apps.intelligence.services import servings
        SystemSetting.objects.update_or_create(key='child_portion', defaults={'value': '0.75'})
        self.assertEqual(servings(1, 4), Decimal('4'))

    def test_too_many_children_rejected(self):
        with self.assertRaises(ValidationError):
            self.results(children=51)

    def test_vegetarian_hard_filter(self):
        results = self.results(vegetarian=True)
        self.assertTrue(results)
        self.assertTrue(all(r.dish.vegetarian for r in results))

    def test_avoid_allergen_hard_filter(self):
        results = self.results(avoid='đậu nành')
        self.assertNotIn(self.dish.pk, [r.dish_id for r in results])

    def test_avoid_unknown_ingredients_excluded(self):
        results = self.results(avoid='sữa')
        self.assertNotIn(self.unknown.pk, [r.dish_id for r in results])

    def test_unknown_ingredients_warning(self):
        result = next(r for r in self.results() if r.dish_id == self.unknown.pk)
        self.assertTrue(result.warning)

    def test_unavailable_dish_excluded(self):
        self.dish.available = False
        self.dish.save()
        self.assertNotIn(self.dish.pk, [r.dish_id for r in self.results()])

    def test_closed_restaurant_excluded(self):
        self.r.accepting_orders = False
        self.r.save()
        self.assertTrue(all(r.dish.restaurant_id != self.r.pk for r in self.results()))

    def test_missing_calories_not_claimed(self):
        self.assertNotIn(self.unknown.pk, [r.dish_id for r in self.results(calories=500)])

    def test_calorie_limit_enforced(self):
        self.assertTrue(all(r.dish.calories <= 250 for r in self.results(calories=250)))

    def test_component_scores_normalized(self):
        self.assertTrue(all(0 <= v <= 1 for r in self.results() for v in r.components.values()))

    def test_scores_ranked(self):
        scores = [r.score for r in self.results()]
        self.assertEqual(scores, sorted(scores, reverse=True))

    def test_guest_cold_start_has_results(self):
        _, results = recommend(None, {'budget': 100000, 'people': 1, 'distance': 10})
        self.assertTrue(results)
        self.assertTrue(all(r.components['history'] == .5 for r in results))

    def test_missing_location_does_not_assume_demo_city(self):
        self.r.latitude = Decimal('21.0278')
        self.r.longitude = Decimal('105.8342')
        self.r.save(update_fields=['latitude', 'longitude'])
        self.assertTrue(self.results())

    def test_user_location_filters_distant_restaurants(self):
        self.assertEqual(self.results(latitude=21.0278, longitude=105.8342, distance=2), [])

    def test_preference_avoid_persisted(self):
        preference = self.customer.preference
        preference.avoid = 'gà'
        preference.save()
        self.assertNotIn(self.dish.pk, [r.dish_id for r in self.results()])

    def test_preference_category_affects_score(self):
        before = next(r for r in self.results() if r.dish_id == self.dish.pk).components['preference']
        self.customer.preference.categories.add(self.category)
        after = next(r for r in self.results() if r.dish_id == self.dish.pk).components['preference']
        self.assertGreater(after, before)

    def test_feedback_affects_next_ranking(self):
        result = next(r for r in self.results() if r.dish_id == self.dish.pk)
        RecommendationFeedback.objects.create(user=self.customer, result=result, liked=False)
        after = next(r for r in self.results() if r.dish_id == self.dish.pk)
        self.assertLess(after.score, result.score)

    def test_query_and_results_persist(self):
        query, results = recommend(self.customer, {'budget': 100000, 'people': 1, 'distance': 10})
        self.assertEqual(query.results.count(), len(results))
        self.assertEqual(query.user, self.customer)
        self.assertTrue(all(r.reasons for r in results))

    def test_menu_estimate_within_budget(self):
        _, menu = suggest_menu(self.customer, {'budget': 1000000, 'people': 4, 'distance': 10})
        self.assertTrue(menu)
        self.assertLessEqual(sum(i['estimate'] for i in menu), 1000000)
        self.assertEqual(len({i['dish'].category_id for i in menu}), len(menu))

    def test_invalid_criteria_rejected(self):
        with self.assertRaises(ValidationError):
            self.results(budget=-1)

    def test_empty_when_no_budget_match(self):
        self.assertEqual(self.results(budget=1), [])
