"""'Với ngần này tiền, đầu bếp nấu tại nhà cho bạn': compare ordering a dish with hiring a chef to cook it."""
from decimal import Decimal
from django.db.models import Case, IntegerField, Value, When
from .models import ServicePackage

INGREDIENT_RATIO = Decimal('.45')  # Same estimate as the recommendation menu: ingredients ≈ 45% of the restaurant price.


def chef_offer(dish, people=4, food_cost=None):
    """`food_cost` is what ordering would cost (defaults to the dish for every person); ingredients are estimated from it."""
    people = max(1, min(int(people or 4), 50))
    food_cost = dish.price * people if food_cost is None else Decimal(food_cost)
    packages = ServicePackage.objects.filter(active=True, chef__approved=True, chef__accepting=True, chef__user__is_active=True,
                                             chef__user__approval='approved', min_people__lte=people, max_people__gte=people)
    whens = [When(chef__signature_dishes=dish, then=Value(2))]
    if dish.vegetarian:
        # Món chay: chỉ đề xuất đầu bếp có nấu chay, ưu tiên đầu bếp thuần chay.
        packages = packages.exclude(chef__vegetarian_type='')
        whens.append(When(chef__vegetarian_type='pure', then=Value(1)))
    packages = packages.select_related('chef').annotate(match=Case(*whens, default=Value(0), output_field=IntegerField()))
    package = packages.order_by('-match', 'price', 'pk').first()
    if not package:
        return None
    ingredients = (food_cost * INGREDIENT_RATIO).quantize(Decimal('1'))
    total = package.price + ingredients
    return {'dish': dish, 'chef': package.chef, 'package': package, 'people': people, 'ingredients': ingredients, 'total': total,
            'per_person': (total / people).quantize(Decimal('1')), 'order_cost': food_cost,
            'signature': package.match == 2, 'hours': package.duration_hours}
