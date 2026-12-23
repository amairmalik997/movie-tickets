import calendar
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from urllib.parse import urlencode

from django.contrib.auth import login as auth_login, logout as auth_logout
from django.contrib.auth.decorators import login_required
from django.contrib.admin.views.decorators import staff_member_required
from django.contrib.auth.models import User
from django.contrib.auth.forms import AuthenticationForm
from django.contrib import messages
from django.db import IntegrityError, transaction
from django.forms import modelformset_factory
from django.db.models.deletion import ProtectedError
from django.db.models import Q, Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.dateparse import parse_date
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from .forms import (
    BookingForm,
    MovieAdminForm,
    PromoCodeAdminForm,
    ProfileForm,
    RegistrationForm,
    ScreeningAdminForm,
    SeatSelectionForm,
    TheaterAdminForm,
)
from .models import Booking, BookingPayment, BookingSeat, Movie, PromoCode, RegistrationProfile, Screening, Theater


PromoCodeFormSet = modelformset_factory(
    PromoCode,
    form=PromoCodeAdminForm,
    extra=1,
)

SEAT_FARES = {
    'A': ('Standard', 180),
    'B': ('Standard', 180),
    'C': ('Premium', 250),
    'D': ('Premium', 250),
    'E': ('Recliner', 350),
}
SEATS_PER_ROW = 8


def _upcoming_screenings(movie):
    now = timezone.localtime()
    return Screening.objects.filter(
        movie=movie,
        is_active=True,
    ).filter(
        Q(show_date__gt=now.date())
        | Q(show_date=now.date(), show_time__gte=now.time())
    ).select_related('theater')


def home(request):
    query = request.GET.get('q', '').strip()
    if query:
        movies = Movie.objects.filter(title__icontains=query) | Movie.objects.filter(
            genre__icontains=query
        )
    else:
        movies = Movie.objects.all()
    return render(request, 'bookshow/home.html', {'movies': movies, 'query': query})


def _safe_next_url(request):
    next_url = request.POST.get('next') or request.GET.get('next')
    if next_url and url_has_allowed_host_and_scheme(
        next_url,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return next_url
    return None


@login_required(login_url='register')
def movie_detail(request, slug):
    movie = get_object_or_404(Movie, slug=slug)
    return render(request, 'bookshow/movie_detail.html', {'movie': movie})


@login_required(login_url='register')
def book_ticket(request, slug):
    movie = get_object_or_404(Movie, slug=slug)
    all_screenings = list(
        _upcoming_screenings(movie).order_by(
            'show_date',
            'theater__name',
            'theater__location',
            'show_time',
        )
    )
    available_dates = sorted({screening.show_date for screening in all_screenings})
    available_date_set = set(available_dates)
    available_months = sorted({show_date.replace(day=1) for show_date in available_dates})
    requested_date = parse_date(request.GET.get('date', ''))
    requested_month_value = request.GET.get('month', '')
    requested_month = parse_date(f'{requested_month_value}-01') if requested_month_value else None
    if requested_date in available_date_set:
        selected_date = requested_date
        calendar_month = requested_date.replace(day=1)
    elif requested_month in available_months:
        calendar_month = requested_month
        selected_date = next(
            show_date for show_date in available_dates
            if show_date.replace(day=1) == calendar_month
        )
    elif available_dates:
        selected_date = available_dates[0]
        calendar_month = selected_date.replace(day=1)
    else:
        selected_date = None
        calendar_month = None

    calendar_weeks = []
    previous_month = None
    next_month = None
    if calendar_month:
        month_index = available_months.index(calendar_month)
        previous_month = available_months[month_index - 1] if month_index > 0 else None
        next_month = available_months[month_index + 1] if month_index + 1 < len(available_months) else None
        for week in calendar.Calendar(firstweekday=6).monthdayscalendar(
            calendar_month.year,
            calendar_month.month,
        ):
            calendar_week = []
            for day_number in week:
                if day_number:
                    calendar_date = date(
                        calendar_month.year,
                        calendar_month.month,
                        day_number,
                    )
                    calendar_week.append({
                        'date': calendar_date,
                        'is_available': calendar_date in available_date_set,
                        'is_selected': calendar_date == selected_date,
                    })
                else:
                    calendar_week.append(None)
            calendar_weeks.append(calendar_week)

    if request.method == 'POST':
        form = BookingForm(request.POST, movie=movie, show_date=selected_date)
        if form.is_valid():
            query = urlencode({'screening': form.cleaned_data['screening'].pk})
            seat_url = reverse('select_seats', kwargs={'slug': movie.slug})
            return redirect(f'{seat_url}?{query}')
    else:
        form = BookingForm(movie=movie, show_date=selected_date)
    screenings = [
        screening for screening in all_screenings
        if screening.show_date == selected_date
    ]
    return render(
        request,
        'bookshow/book_ticket.html',
        {
            'movie': movie,
            'form': form,
            'available_dates': available_dates,
            'selected_date': selected_date,
            'calendar_month': calendar_month,
            'calendar_weeks': calendar_weeks,
            'previous_month': previous_month,
            'next_month': next_month,
            'screenings': screenings,
            'has_screenings': bool(screenings),
        },
    )


def _seat_map(booked_seats):
    rows = []
    choices = []
    for row, (category, fare) in SEAT_FARES.items():
        seats = []
        for seat_index in range(1, SEATS_PER_ROW + 1):
            number = f'{row}{seat_index}'
            seats.append({
                'number': number,
                'category': category,
                'fare': fare,
                'available': number not in booked_seats,
            })
            choices.append((number, number))
        rows.append({
            'label': row,
            'category': category,
            'fare': fare,
            'seats': seats,
        })
    return rows, choices


@login_required(login_url='register')
def select_seats(request, slug):
    movie = get_object_or_404(Movie, slug=slug)

    selection_data = request.POST if request.method == 'POST' else request.GET
    screening = _upcoming_screenings(movie).filter(
        pk=selection_data.get('screening'),
    ).first()
    if screening is None:
        return redirect('book_ticket', slug=slug)

    show_date = screening.show_date
    show_time = screening.show_time.strftime('%H:%M')
    booked_seats = set(
        BookingSeat.objects.filter(
            screening=screening,
        ).values_list('seat_number', flat=True)
    )
    seat_rows, seat_choices = _seat_map(booked_seats)
    form = SeatSelectionForm(
        request.POST if request.method == 'POST' else None,
        choices=seat_choices,
    )

    if request.method == 'POST' and form.is_valid():
        selected_seats = form.cleaned_data['seats']
        if booked_seats.intersection(selected_seats):
            form.add_error(None, 'One or more selected seats are no longer available. Choose different seats.')
        else:
            try:
                with transaction.atomic():
                    booking = Booking.objects.create(
                        movie_slug=movie.slug,
                        movie_title=movie.title,
                        user=request.user,
                        show_date=show_date,
                        show_time=show_time,
                        screening=screening,
                    )
                    BookingSeat.objects.bulk_create([
                        BookingSeat(
                            booking=booking,
                            screening=screening,
                            movie_slug=movie.slug,
                            show_date=show_date,
                            show_time=show_time,
                            seat_number=seat_number,
                            fare=SEAT_FARES[seat_number[0]][1],
                        )
                        for seat_number in selected_seats
                    ])
            except IntegrityError:
                seat_is_now_booked = BookingSeat.objects.filter(
                    screening=screening,
                    seat_number__in=selected_seats,
                ).exists()
                if not seat_is_now_booked:
                    raise
                form.add_error(None, 'A selected seat was just booked. Please choose available seats.')
            else:
                return redirect('ticket_summary', booking_id=booking.pk)

        booked_seats = set(
            BookingSeat.objects.filter(
                screening=screening,
            ).values_list('seat_number', flat=True)
        )
        seat_rows, seat_choices = _seat_map(booked_seats)

    return render(
        request,
        'bookshow/select_seats.html',
        {
            'movie': movie,
            'form': form,
            'seat_rows': seat_rows,
            'show_date': show_date,
            'show_time_label': screening.show_time.strftime('%I:%M %p'),
            'theater': screening.theater,
            'screen_name': screening.screen_name,
            'screening': screening,
            'selected_seats': request.POST.getlist('seats') if request.method == 'POST' else [],
        },
    )


def _booking_for_user(request, booking_id):
    return get_object_or_404(
        Booking.objects.select_related(
            'screening__movie',
            'screening__theater',
            'promo_code',
        ).prefetch_related('seats'),
        pk=booking_id,
        user=request.user,
    )


def _booking_total(booking):
    return sum(
        (seat.fare for seat in booking.seats.all()),
        Decimal('0.00'),
    )


def _booking_payable_total(booking):
    return max(_booking_total(booking) - booking.discount_amount, Decimal('0.00'))


@login_required(login_url='register')
def ticket_summary(request, booking_id):
    booking = _booking_for_user(request, booking_id)
    if request.method == 'POST':
        if request.POST.get('promo_action') == 'remove':
            booking.promo_code = None
            booking.promo_code_text = ''
            booking.discount_percent = Decimal('0.00')
            booking.discount_amount = Decimal('0.00')
            booking.save(update_fields=[
                'promo_code',
                'promo_code_text',
                'discount_percent',
                'discount_amount',
            ])
            messages.success(request, 'Promo code removed.')
            return redirect('ticket_summary', booking_id=booking.pk)

        code = request.POST.get('promo_code', '').strip().upper()
        screening = booking.screening
        promo = None
        if code and screening and screening.is_active:
            promo = PromoCode.objects.filter(
                code__iexact=code,
                is_active=True,
                movie_id=screening.movie_id,
                screenings=screening,
            ).first()
        if promo is None:
            messages.error(
                request,
                'That promo code is invalid or does not apply to this movie, theater, and showtime.',
            )
        else:
            base_total = _booking_total(booking)
            if base_total < promo.minimum_fare:
                messages.error(
                    request,
                    f'This promo code requires a minimum ticket total of ₹{promo.minimum_fare:.2f}.',
                )
                return redirect('ticket_summary', booking_id=booking.pk)
            booking.promo_code = promo
            booking.promo_code_text = promo.code
            booking.discount_percent = promo.discount_percent
            booking.discount_amount = (
                base_total * promo.discount_percent / Decimal('100')
            ).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
            booking.save(update_fields=[
                'promo_code',
                'promo_code_text',
                'discount_percent',
                'discount_amount',
            ])
            messages.success(request, f'Promo code {promo.code} applied.')
        return redirect('ticket_summary', booking_id=booking.pk)

    customer_name = RegistrationProfile.objects.filter(
        user=request.user,
    ).values_list('full_name', flat=True).first() or request.user.get_full_name() or request.user.username
    total_fare = _booking_total(booking)
    return render(
        request,
        'bookshow/ticket_summary.html',
        {
            'booking': booking,
            'customer_name': customer_name,
            'total_fare': total_fare,
            'payable_total': max(total_fare - booking.discount_amount, Decimal('0.00')),
        },
    )


@login_required(login_url='register')
def pay_booking(request, booking_id):
    booking = _booking_for_user(request, booking_id)
    BookingPayment.objects.get_or_create(
        booking=booking,
        defaults={
            'booking_reference': booking.pk,
            'customer_name': (
                RegistrationProfile.objects.filter(user=request.user)
                .values_list('full_name', flat=True)
                .first()
                or request.user.get_full_name()
                or request.user.username
            ),
            'movie_title': booking.movie_title,
            'amount': _booking_payable_total(booking),
        },
    )
    return render(request, 'bookshow/payment.html')


@login_required(login_url='register')
def profile_view(request):
    profile = RegistrationProfile.objects.filter(user=request.user).first()
    if request.method == 'POST':
        form = ProfileForm(request.POST, user=request.user, instance=profile)
        if form.is_valid():
            form.save()
            messages.success(request, 'Your profile has been updated.')
            return redirect('profile')
    else:
        form = ProfileForm(user=request.user, instance=profile)
    return render(
        request,
        'bookshow/profile.html',
        {'profile': profile, 'form': form},
    )


@login_required(login_url='register')
def booking_history(request):
    bookings = Booking.objects.filter(
        user=request.user,
    ).select_related('screening__theater').prefetch_related('seats').order_by('-created_at', '-pk')
    for booking in bookings:
        booking.total_fare = _booking_payable_total(booking)
    return render(request, 'bookshow/booking_history.html', {'bookings': bookings})


@login_required(login_url='register')
def about(request):
    return render(request, 'bookshow/about.html')


def register(request):
    if request.user.is_authenticated:
        return redirect('home')

    next_url = _safe_next_url(request)
    if request.method == 'POST':
        form = RegistrationForm(request.POST)
        if form.is_valid():
            form.save()
            login_url = reverse('login')
            if next_url:
                login_url = f'{login_url}?{urlencode({"next": next_url})}'
            return redirect(login_url)
    else:
        form = RegistrationForm()
    return render(
        request,
        'bookshow/register.html',
        {'form': form, 'next': next_url},
    )


def login_view(request):
    next_url = _safe_next_url(request)
    if request.user.is_authenticated:
        return redirect(next_url or 'home')

    form = AuthenticationForm(request, data=request.POST or None)
    if request.method == 'POST' and form.is_valid():
        auth_login(request, form.get_user())
        if form.get_user().is_superuser:
            return redirect(next_url or 'admin_dashboard')
        return redirect(next_url or 'home')
    return render(
        request,
        'bookshow/login.html',
        {'form': form, 'next': next_url},
    )


@require_POST
def logout_view(request):
    auth_logout(request)
    return redirect('home')


def _superuser_required(view):
    return staff_member_required(view, login_url='login')


@_superuser_required
def admin_dashboard(request):
    if not request.user.is_superuser:
        return redirect('home')
    recent_bookings = Booking.objects.select_related('user', 'screening__theater').prefetch_related('seats').order_by('-created_at')[:8]
    for booking in recent_bookings:
        booking.total_fare = _booking_payable_total(booking)
    recent_payments = BookingPayment.objects.all()[:8]
    return render(request, 'bookshow/admin_dashboard.html', {
        'active_section': 'dashboard',
        'movie_count': Movie.objects.count(),
        'theater_count': Theater.objects.count(),
        'screening_count': Screening.objects.count(),
        'booking_count': Booking.objects.count(),
        'recorded_revenue': BookingPayment.objects.aggregate(total=Sum('amount'))['total'] or Decimal('0.00'),
        'promo_code_count': PromoCode.objects.count(),
        'user_count': User.objects.count(),
        'recent_bookings': recent_bookings,
        'recent_payments': recent_payments,
    })


@_superuser_required
def admin_transactions(request):
    if not request.user.is_superuser:
        return redirect('home')
    payments = BookingPayment.objects.all()
    return render(request, 'bookshow/admin_transactions.html', {
        'active_section': 'transactions',
        'payments': payments,
        'recorded_revenue': payments.aggregate(total=Sum('amount'))['total'] or Decimal('0.00'),
    })


@_superuser_required
def admin_movies(request):
    if not request.user.is_superuser:
        return redirect('home')
    return render(request, 'bookshow/admin_list.html', {
        'active_section': 'movies',
        'title': 'Movies',
        'add_url': 'admin_movie_add',
        'empty_message': 'No movies have been added.',
        'columns': ('Title', 'Genre', 'Year', 'Duration'),
        'rows': [{
            'name': movie.title,
            'values': (movie.title, movie.genre, movie.year, movie.duration),
            'edit_url': 'admin_movie_edit',
            'delete_url': 'admin_movie_delete',
            'pk': movie.pk,
        } for movie in Movie.objects.all()],
    })


@_superuser_required
def admin_movie_form(request, pk=None):
    if not request.user.is_superuser:
        return redirect('home')
    movie = get_object_or_404(Movie, pk=pk) if pk else None
    next_url = _safe_next_url(request)
    form = MovieAdminForm(request.POST or None, instance=movie)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Movie saved successfully.')
        return redirect(next_url or 'admin_movies')
    return render(request, 'bookshow/admin_form.html', {
        'active_section': 'movies',
        'title': 'Edit movie' if movie else 'Add movie',
        'form': form,
        'cancel_url': 'admin_movies',
        'cancel_href': next_url or reverse('admin_movies'),
    })


@require_POST
@_superuser_required
def admin_movie_delete(request, pk):
    if not request.user.is_superuser:
        return redirect('home')
    movie = get_object_or_404(Movie, pk=pk)
    next_url = _safe_next_url(request)
    try:
        with transaction.atomic():
            BookingSeat.objects.filter(
                Q(screening__movie=movie) | Q(movie_slug=movie.slug)
            ).delete()
            Booking.objects.filter(
                Q(screening__movie=movie) | Q(movie_slug=movie.slug)
            ).delete()
            Screening.objects.filter(movie=movie).delete()
            movie.delete()
    except ProtectedError:
        messages.error(request, 'The movie could not be deleted. Please try again.')
    else:
        messages.success(request, 'Movie deleted.')
    return redirect(next_url or 'admin_movies')


@_superuser_required
def admin_theaters(request):
    if not request.user.is_superuser:
        return redirect('home')
    return render(request, 'bookshow/admin_list.html', {
        'active_section': 'theaters',
        'title': 'Theaters',
        'add_url': 'admin_theater_add',
        'empty_message': 'No theaters have been added.',
        'columns': ('Name', 'Location'),
        'rows': [{
            'name': theater.name,
            'values': (theater.name, theater.location),
            'edit_url': 'admin_theater_edit',
            'delete_url': 'admin_theater_delete',
            'pk': theater.pk,
        } for theater in Theater.objects.all()],
    })


@_superuser_required
def admin_theater_form(request, pk=None):
    if not request.user.is_superuser:
        return redirect('home')
    theater = get_object_or_404(Theater, pk=pk) if pk else None
    form = TheaterAdminForm(request.POST or None, instance=theater)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Theater saved successfully.')
        return redirect('admin_theaters')
    return render(request, 'bookshow/admin_form.html', {
        'active_section': 'theaters',
        'title': 'Edit theater' if theater else 'Add theater',
        'form': form,
        'cancel_url': 'admin_theaters',
    })


@require_POST
@_superuser_required
def admin_theater_delete(request, pk):
    if not request.user.is_superuser:
        return redirect('home')
    theater = get_object_or_404(Theater, pk=pk)
    try:
        theater.delete()
    except ProtectedError:
        messages.error(request, 'This theater cannot be deleted because it has screenings.')
    else:
        messages.success(request, 'Theater deleted.')
    return redirect('admin_theaters')


@_superuser_required
def admin_screenings(request):
    if not request.user.is_superuser:
        return redirect('home')
    screenings = Screening.objects.select_related('movie', 'theater').all()
    return render(request, 'bookshow/admin_list.html', {
        'active_section': 'screenings',
        'title': 'Screenings',
        'add_url': 'admin_screening_add',
        'empty_message': 'No screenings have been scheduled.',
        'columns': ('Movie', 'Theater', 'Screen', 'Date', 'Time', 'Active'),
        'rows': [{
            'name': str(screening),
            'values': (
                screening.movie.title,
                screening.theater.name,
                screening.screen_name,
                screening.show_date,
                screening.show_time,
                'Yes' if screening.is_active else 'No',
            ),
            'edit_url': 'admin_screening_edit',
            'delete_url': 'admin_screening_delete',
            'pk': screening.pk,
        } for screening in screenings],
    })


@_superuser_required
def admin_screening_form(request, pk=None):
    if not request.user.is_superuser:
        return redirect('home')
    screening = get_object_or_404(Screening, pk=pk) if pk else None
    form = ScreeningAdminForm(request.POST or None, instance=screening)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Screening saved successfully.')
        return redirect('admin_screenings')
    return render(request, 'bookshow/admin_form.html', {
        'active_section': 'screenings',
        'title': 'Edit screening' if screening else 'Add screening',
        'form': form,
        'cancel_url': 'admin_screenings',
    })


@require_POST
@_superuser_required
def admin_screening_delete(request, pk):
    if not request.user.is_superuser:
        return redirect('home')
    screening = get_object_or_404(Screening, pk=pk)
    screening.delete()
    messages.success(request, 'Screening deleted.')
    return redirect('admin_screenings')


@_superuser_required
def admin_bookings(request):
    if not request.user.is_superuser:
        return redirect('home')
    bookings = Booking.objects.select_related('user', 'screening__theater').prefetch_related('seats').order_by('-created_at')
    for booking in bookings:
        booking.total_fare = _booking_payable_total(booking)
    return render(request, 'bookshow/admin_bookings.html', {
        'active_section': 'bookings',
        'bookings': bookings,
    })


@require_POST
@_superuser_required
def admin_booking_delete(request, pk):
    if not request.user.is_superuser:
        return redirect('home')
    booking = get_object_or_404(Booking, pk=pk)
    booking.delete()
    messages.success(request, 'Booking cancelled.')
    return redirect('admin_bookings')


@_superuser_required
def admin_users(request):
    if not request.user.is_superuser:
        return redirect('home')
    users = User.objects.select_related('profile').order_by('-date_joined')
    return render(request, 'bookshow/admin_users.html', {
        'active_section': 'users',
        'users': users,
    })


@_superuser_required
def admin_promo_codes(request):
    if not request.user.is_superuser:
        return redirect('home')
    promo_codes = PromoCode.objects.select_related('movie').prefetch_related(
        'screenings',
        'screenings__theater',
    )
    rows = []
    for promo in promo_codes:
        screenings = list(promo.screenings.all())
        rows.append({
            'name': promo.code,
            'values': (
                promo.code,
                promo.movie.title,
                ', '.join(dict.fromkeys(screening.theater.name for screening in screenings)),
                ', '.join(
                    f'{screening.theater.name} · {screening.screen_name} · '
                    f'{screening.show_date:%b %d} {screening.show_time:%I:%M %p}'
                    for screening in screenings
                ),
                f'{promo.discount_percent}%',
                f'₹{promo.minimum_fare:.2f}',
                'Yes' if promo.is_active else 'No',
            ),
            'edit_url': 'admin_promo_code_edit',
            'delete_url': 'admin_promo_code_delete',
            'pk': promo.pk,
        })
    return render(request, 'bookshow/admin_list.html', {
        'active_section': 'promo_codes',
        'title': 'Promo Codes',
        'add_url': 'admin_promo_code_add',
        'bulk_add_url': 'admin_promo_code_bulk_add',
        'empty_message': 'No promo codes have been created.',
        'columns': (
            'Code',
            'Movie',
            'Theaters',
            'Eligible screenings',
            'Discount',
            'Minimum ticket total',
            'Active',
        ),
        'rows': rows,
    })


@_superuser_required
def admin_promo_code_form(request, pk=None):
    if not request.user.is_superuser:
        return redirect('home')
    promo_code = get_object_or_404(PromoCode, pk=pk) if pk else None
    form = PromoCodeAdminForm(request.POST or None, instance=promo_code)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Promo code saved successfully.')
        return redirect('admin_promo_codes')
    return render(request, 'bookshow/admin_form.html', {
        'active_section': 'promo_codes',
        'title': 'Edit promo code' if promo_code else 'Add promo code',
        'form': form,
        'cancel_url': 'admin_promo_codes',
        'promo_code_form': True,
    })


@_superuser_required
def admin_promo_code_bulk_add(request):
    if not request.user.is_superuser:
        return redirect('home')
    formset = PromoCodeFormSet(
        request.POST or None,
        queryset=PromoCode.objects.none(),
    )
    if request.method == 'POST' and formset.is_valid():
        created_count = sum(
            1 for form in formset.forms
            if form.has_changed() and form.cleaned_data
        )
        if created_count:
            formset.save()
            messages.success(request, f'{created_count} promo code(s) created.')
            return redirect('admin_promo_codes')
        formset.add_error(None, 'Enter at least one promo code.')
    return render(request, 'bookshow/admin_promo_bulk_form.html', {
        'active_section': 'promo_codes',
        'page_title': 'Create multiple promo codes',
        'formset': formset,
    })


@require_POST
@_superuser_required
def admin_promo_code_delete(request, pk):
    if not request.user.is_superuser:
        return redirect('home')
    promo_code = get_object_or_404(PromoCode, pk=pk)
    promo_code.delete()
    messages.success(request, 'Promo code deleted.')
    return redirect('admin_promo_codes')

# Create your views here.
