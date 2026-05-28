from django.contrib import admin
from .models import *

# Register your models here.
admin.site.register(Signup)
admin.site.register(Feedback)
admin.site.register(Movie)
admin.site.register(Review)
admin.site.register(Contact)
from .models import PreloadProgress


class PreloadProgressAdmin(admin.ModelAdmin):
	list_display = ('key', 'status', 'current', 'total', 'current_model', 'started_at', 'finished_at')
	readonly_fields = ('started_at', 'finished_at')
	search_fields = ('key', 'current_model')
	list_filter = ('status',)


admin.site.register(PreloadProgress, PreloadProgressAdmin)