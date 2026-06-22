from rest_framework.routers import DefaultRouter

from .serializers import ServiceCategoryViewSet

router = DefaultRouter()
router.register(r'categories', ServiceCategoryViewSet, basename='category')

urlpatterns = router.urls
