from django.contrib import admin

from .forms import PromoCodeAdminForm
from .models import Booking, BookingSeat, Movie, PromoCode, RegistrationProfile, Screening, Theater


@admin.register(Movie)
class MovieAdmin(admin.ModelAdmin):
    list_display = ('title', 'genre', 'year', 'sort_order')
    list_editable = ('sort_order',)
    list_filter = ('genre', 'year')
    search_fields = ('title', 'genre', 'description')
    prepopulated_fields = {'slug': ('title',)}


@admin.register(Theater)
class TheaterAdmin(admin.ModelAdmin):
    list_display = ('name', 'location')
    search_fields = ('name', 'location')


@admin.register(Screening)
class ScreeningAdmin(admin.ModelAdmin):
    list_display = ('movie', 'theater', 'screen_name', 'show_date', 'show_time', 'is_active')
    list_filter = ('is_active', 'show_date', 'theater')
    search_fields = ('movie__title', 'theater__name', 'theater__location', 'screen_name')
    autocomplete_fields = ('movie', 'theater')


admin.site.register(Booking)
admin.site.register(BookingSeat)
admin.site.register(RegistrationProfile)


@admin.register(PromoCode)
class PromoCodeAdmin(admin.ModelAdmin):
    form = PromoCodeAdminForm
    list_display = ('code', 'movie', 'discount_percent', 'minimum_fare', 'is_active')
    list_filter = ('is_active', 'movie')
    search_fields = ('code', 'movie__title')
