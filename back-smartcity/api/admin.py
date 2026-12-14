from django.contrib import admin
from .models import User, Signalement, Image, MlModel, Prediction, Notification

admin.site.register(User)
admin.site.register(Signalement)
admin.site.register(Image)
admin.site.register(MlModel)
admin.site.register(Prediction)
admin.site.register(Notification)