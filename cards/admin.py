from django.contrib import admin

from .models import Flashcard, Notebook, ReviewLog, Subject

admin.site.register(Notebook)
admin.site.register(Subject)


@admin.register(Flashcard)
class FlashcardAdmin(admin.ModelAdmin):
    list_display = ("front", "subject", "due", "interval", "ease", "lapses")
    list_filter = ("subject__notebook", "subject")
    search_fields = ("front", "back")


admin.site.register(ReviewLog)
