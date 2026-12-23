from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import UserCreationForm
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from .models import Movie, PromoCode, RegistrationProfile, Screening, Theater


class MovieAdminForm(forms.ModelForm):
    class Meta:
        model = Movie
        fields = ('title', 'slug', 'genre', 'year', 'duration', 'poster', 'description', 'leads', 'cast', 'sort_order')


class TheaterAdminForm(forms.ModelForm):
    class Meta:
        model = Theater
        fields = ('name', 'location')


class ScreeningAdminForm(forms.ModelForm):
    class Meta:
        model = Screening
        fields = ('movie', 'theater', 'screen_name', 'show_date', 'show_time', 'is_active')


class ScreeningPromoCheckboxSelect(forms.CheckboxSelectMultiple):
    def create_option(self, name, value, label, selected, index, subindex=None, attrs=None):
        option = super().create_option(
            name,
            value,
            label,
            selected,
            index,
            subindex=subindex,
            attrs=attrs,
        )
        screening = getattr(value, 'instance', None)
        if screening:
            option['attrs']['data-movie-id'] = str(screening.movie_id)
            option['attrs']['data-theater-id'] = str(screening.theater_id)
        return option


class ScreeningPromoMultipleChoiceField(forms.ModelMultipleChoiceField):
    def label_from_instance(self, screening):
        return (
            f'{screening.movie.title} · {screening.theater.name}, '
            f'{screening.theater.location} · {screening.screen_name} · '
            f'{screening.show_date:%b %d, %Y} · {screening.show_time:%I:%M %p}'
        )


class PromoCodeAdminForm(forms.ModelForm):
    screenings = ScreeningPromoMultipleChoiceField(
        queryset=Screening.objects.none(),
        widget=ScreeningPromoCheckboxSelect(),
    )

    class Meta:
        model = PromoCode
        fields = (
            'code',
            'movie',
            'screenings',
            'discount_percent',
            'minimum_fare',
            'is_active',
        )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['screenings'].queryset = Screening.objects.select_related(
            'movie',
            'theater',
        )
        self.fields['screenings'].help_text = (
            'Only screenings matching the selected movie are shown. Select eligible '
            'theaters, screens, dates, and times for this movie. '
            'To remove one show from this code, uncheck it and save.'
        )
        self.fields['minimum_fare'].label = 'Minimum ticket total (₹)'
        self.fields['minimum_fare'].help_text = (
            'The pre-discount total for selected seats must reach this amount. '
            'Use 0 for no minimum.'
        )

    def clean_code(self):
        code = self.cleaned_data['code'].strip().upper()
        if not code:
            raise forms.ValidationError('Enter a promo code.')
        existing_codes = PromoCode.objects.filter(code__iexact=code)
        if self.instance.pk:
            existing_codes = existing_codes.exclude(pk=self.instance.pk)
        if existing_codes.exists():
            raise forms.ValidationError('This promo code already exists.')
        return code

    def clean(self):
        cleaned_data = super().clean()
        movie = cleaned_data.get('movie')
        screenings = cleaned_data.get('screenings')
        if screenings and movie:
            if screenings.exclude(movie=movie).exists():
                self.add_error(
                    'screenings',
                    'Every selected screening must match the chosen movie.',
                )
        return cleaned_data


class RegistrationForm(UserCreationForm):
    full_name = forms.CharField(max_length=150)
    email = forms.EmailField()
    mobile_number = forms.CharField(max_length=20, label='Mobile number')
    locality = forms.CharField(max_length=150)
    city = forms.CharField(max_length=100)
    pincode = forms.CharField(max_length=12, label='Pincode')

    class Meta(UserCreationForm.Meta):
        model = get_user_model()
        fields = (
            'username',
            'full_name',
            'email',
            'mobile_number',
            'locality',
            'city',
            'pincode',
        )

    def clean_email(self):
        email = self.cleaned_data['email']
        if RegistrationProfile.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError('An account with this email already exists.')
        return email

    @transaction.atomic
    def save(self):
        user = super().save(commit=False)
        user.email = self.cleaned_data['email']
        user.save()
        RegistrationProfile.objects.create(
            user=user,
            full_name=self.cleaned_data['full_name'],
            email=self.cleaned_data['email'],
            mobile_number=self.cleaned_data['mobile_number'],
            locality=self.cleaned_data['locality'],
            city=self.cleaned_data['city'],
            pincode=self.cleaned_data['pincode'],
        )
        return user


class ProfileForm(forms.ModelForm):
    username = forms.CharField(max_length=150)

    class Meta:
        model = RegistrationProfile
        fields = (
            'username',
            'full_name',
            'email',
            'mobile_number',
            'locality',
            'city',
            'pincode',
        )

    def __init__(self, *args, user, **kwargs):
        self.user = user
        super().__init__(*args, **kwargs)
        self.fields['username'].initial = user.get_username()
        if not self.instance.pk:
            self.fields['email'].initial = user.email

    def clean_username(self):
        username = self.cleaned_data['username']
        users = get_user_model()._default_manager.filter(username__iexact=username)
        if users.exclude(pk=self.user.pk).exists():
            raise forms.ValidationError('This username is already taken.')
        return username

    def clean_email(self):
        email = self.cleaned_data['email']
        profiles = RegistrationProfile.objects.filter(email__iexact=email)
        if self.instance.pk:
            profiles = profiles.exclude(pk=self.instance.pk)
        if profiles.exists():
            raise forms.ValidationError('An account with this email already exists.')
        return email

    def save(self, commit=True):
        profile = super().save(commit=False)
        profile.user = self.user
        if commit:
            with transaction.atomic():
                profile.save()
                self.user.username = self.cleaned_data['username']
                self.user.email = profile.email
                self.user.save(update_fields=['username', 'email'])
        return profile


class ScreeningChoiceField(forms.ModelChoiceField):
    def label_from_instance(self, screening):
        return (
            f'{screening.show_date:%A, %B %d, %Y} · '
            f'{screening.show_time:%I:%M %p} · {screening.theater.name}, '
            f'{screening.theater.location} · {screening.screen_name}'
        )


class BookingForm(forms.Form):
    screening = ScreeningChoiceField(
        queryset=Screening.objects.none(),
        empty_label='Choose a scheduled showtime',
        label='Movie, theater, date and time',
    )

    def __init__(self, *args, movie, show_date=None, **kwargs):
        super().__init__(*args, **kwargs)
        now = timezone.localtime()
        screenings = Screening.objects.filter(
            movie=movie,
            is_active=True,
        ).filter(
            Q(show_date__gt=now.date())
            | Q(show_date=now.date(), show_time__gte=now.time())
        )
        if show_date:
            screenings = screenings.filter(show_date=show_date)
        self.fields['screening'].queryset = screenings.select_related('movie', 'theater')


class SeatSelectionForm(forms.Form):
    seats = forms.MultipleChoiceField(
        required=True,
        error_messages={'required': 'Select at least one available seat.'},
    )

    def __init__(self, *args, choices=(), **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['seats'].choices = choices

    def clean_seats(self):
        seats = self.cleaned_data['seats']
        if len(seats) != len(set(seats)):
            raise forms.ValidationError('A seat can only be selected once.')
        return seats
