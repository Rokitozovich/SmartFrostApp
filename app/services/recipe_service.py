from app import db
from app.models import Product, Recipe, RecipeIngredient


DEFAULT_RECIPES = [
    {
        "title": "Омлет с сыром",
        "category": "Завтрак",
        "short_description": "Простой и быстрый завтрак из яиц, молока и сыра.",
        "instructions": (
            "1. Взбей яйца с молоком.\n"
            "2. Натри сыр.\n"
            "3. Разогрей сковороду и вылей смесь.\n"
            "4. Добавь сыр сверху.\n"
            "5. Готовь на среднем огне до готовности."
        ),
        "ingredients": [
            {"name": "яйца", "amount": "2-3 шт"},
            {"name": "молоко", "amount": "100 мл"},
            {"name": "сыр", "amount": "50 г"},
        ],
    },
    {
        "title": "Салат с курицей и яблоком",
        "category": "Салат",
        "short_description": "Лёгкий салат с курицей, яблоком и сыром.",
        "instructions": (
            "1. Отвари или обжарь куриное филе.\n"
            "2. Нарежь яблоко и сыр.\n"
            "3. Смешай все ингредиенты.\n"
            "4. По желанию добавь йогурт или лёгкую заправку.\n"
            "5. Подавай охлаждённым."
        ),
        "ingredients": [
            {"name": "куриное филе", "amount": "200 г"},
            {"name": "яблоки", "amount": "1 шт"},
            {"name": "сыр", "amount": "60 г"},
        ],
    },
    {
        "title": "Фруктовый йогурт",
        "category": "Десерт",
        "short_description": "Полезный перекус из йогурта и фруктов.",
        "instructions": (
            "1. Возьми йогурт в миску.\n"
            "2. Нарежь яблоки или другие фрукты.\n"
            "3. Смешай и подавай.\n"
            "4. При желании охлади перед подачей."
        ),
        "ingredients": [
            {"name": "йогурт", "amount": "1 упаковка"},
            {"name": "яблоки", "amount": "1-2 шт"},
        ],
    },
    {
        "title": "Запечённая курица с сыром",
        "category": "Горячее",
        "short_description": "Нежное куриное филе, запечённое под сыром.",
        "instructions": (
            "1. Нарежь куриное филе порционно.\n"
            "2. Выложи в форму для запекания.\n"
            "3. Сверху добавь тёртый сыр.\n"
            "4. Запекай до готовности около 25-30 минут.\n"
            "5. Подавай горячим."
        ),
        "ingredients": [
            {"name": "куриное филе", "amount": "300 г"},
            {"name": "сыр", "amount": "80 г"},
        ],
    },
    {
        "title": "Молочный коктейль с яблоком",
        "category": "Напиток",
        "short_description": "Освежающий напиток из молока и яблок.",
        "instructions": (
            "1. Нарежь яблоко кусочками.\n"
            "2. Добавь яблоко и молоко в блендер.\n"
            "3. Взбей до однородности.\n"
            "4. Подавай сразу после приготовления."
        ),
        "ingredients": [
            {"name": "молоко", "amount": "250 мл"},
            {"name": "яблоки", "amount": "1 шт"},
        ],
    },
]


def seed_default_recipes():
    existing_count = Recipe.query.count()
    if existing_count > 0:
        return

    for recipe_data in DEFAULT_RECIPES:
        recipe = Recipe(
            title=recipe_data["title"],
            category=recipe_data["category"],
            short_description=recipe_data["short_description"],
            instructions=recipe_data["instructions"]
        )
        db.session.add(recipe)
        db.session.flush()

        for ingredient in recipe_data["ingredients"]:
            db.session.add(
                RecipeIngredient(
                    recipe_id=recipe.id,
                    name=ingredient["name"],
                    amount=ingredient["amount"]
                )
            )

    db.session.commit()


def normalize_text(value):
    return (value or "").strip().lower()


def get_user_products_for_recipes(user_id):
    return Product.query.filter_by(user_id=user_id, is_deleted=False).all()


def ingredient_matches_product(ingredient_name, product):
    ingredient_name = normalize_text(ingredient_name)
    product_name = normalize_text(product.name)
    product_category = normalize_text(product.category)

    return (
        ingredient_name in product_name
        or product_name in ingredient_name
        or ingredient_name in product_category
    )


def get_recipe_analysis(recipe, user_products):
    available = []
    missing = []

    for ingredient in recipe.ingredients:
        matched_product = None

        for product in user_products:
            if ingredient_matches_product(ingredient.name, product):
                matched_product = product
                break

        ingredient_info = {
            "name": ingredient.name,
            "amount": ingredient.amount,
            "matched_product": matched_product
        }

        if matched_product:
            available.append(ingredient_info)
        else:
            missing.append(ingredient_info)

    total_count = len(recipe.ingredients)
    available_count = len(available)
    missing_count = len(missing)
    can_cook = missing_count == 0 and total_count > 0

    return {
        "recipe": recipe,
        "available": available,
        "missing": missing,
        "available_count": available_count,
        "missing_count": missing_count,
        "total_count": total_count,
        "can_cook": can_cook
    }


def get_recipes_for_user(user_id):
    user_products = get_user_products_for_recipes(user_id)
    recipes = Recipe.query.order_by(Recipe.title.asc()).all()

    analyses = []
    for recipe in recipes:
        analyses.append(get_recipe_analysis(recipe, user_products))

    analyses.sort(key=lambda item: (not item["can_cook"], item["missing_count"], item["recipe"].title))
    return analyses


def get_recipe_detail_for_user(user_id, recipe_id):
    user_products = get_user_products_for_recipes(user_id)
    recipe = Recipe.query.get_or_404(recipe_id)
    return get_recipe_analysis(recipe, user_products)