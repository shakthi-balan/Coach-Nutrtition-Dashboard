# Import all models so Base.metadata is fully populated when create_all() runs.
# Without these imports, init_db() would create an empty schema.
from app.models.user import User  # noqa: F401
from app.models.client import Client, CoachAssignment  # noqa: F401
from app.models.plan import NutritionPlan  # noqa: F401
