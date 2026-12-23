from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator, RegexValidator
from django.db import models


class Movie(models.Model):
    slug = models.SlugField(max_length=150, unique=True)
    title = models.CharField(max_length=150)
    genre = models.CharField(max_length=150)
    year = models.PositiveSmallIntegerField()
    duration = models.CharField(max_length=50)
    poster = models.URLField(blank=True)
    description = models.TextField()
    leads = models.TextField(blank=True, help_text='Separate names with commas.')
    cast = models.TextField(blank=True, help_text='Separate names with commas.')
    sort_order = models.PositiveIntegerField(default=1000)

    class Meta:
        ordering = ['sort_order', 'title']

    def __str__(self):
        return self.title


class Theater(models.Model):
    name = models.CharField(max_length=150)
    location = models.CharField(max_length=200)

    class Meta:
        ordering = ['name', 'location']
        constraints = [
            models.UniqueConstraint(
                fields=['name', 'location'],
                name='unique_theater_location',
            ),
        ]

    def __str__(self):
        return f'{self.name} · {self.location}'


class Screening(models.Model):
    movie = models.ForeignKey(Movie, on_delete=models.PROTECT, related_name='screenings')
    theater = models.ForeignKey(Theater, on_delete=models.PROTECT, related_name='screenings')
    screen_name = models.CharField(max_length=50, default='Screen 1')
    show_date = models.DateField()
    show_time = models.TimeField()
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['show_date', 'show_time', 'theater__name']
        constraints = [
            models.UniqueConstraint(
                fields=['theater', 'screen_name', 'show_date', 'show_time'],
                name='unique_theater_screening_slot',
            ),
        ]

    def __str__(self):
        return (
            f'{self.movie.title} · {self.show_date:%b %d, %Y} '
            f'{self.show_time:%I:%M %p} · {self.theater}'
        )


class PromoCode(models.Model):
    code = models.CharField(max_length=40, unique=True)
    movie = models.ForeignKey(
        Movie,
        on_delete=models.CASCADE,
        related_name='promo_codes',
    )
    screenings = models.ManyToManyField(
        Screening,
        related_name='promo_codes',
    )
    discount_percent = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        validators=[MinValueValidator(0.01), MaxValueValidator(100)],
    )
    minimum_fare = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=0,
        validators=[MinValueValidator(0)],
    )
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['code']

    def save(self, *args, **kwargs):
        self.code = self.code.strip().upper()
        super().save(*args, **kwargs)

    def __str__(self):
        return f'{self.code} · {self.movie.title}'


class Booking(models.Model):
    SHOW_TIMES = [
        ('10:00', '10:00 AM'),
        ('13:30', '1:30 PM'),
        ('17:00', '5:00 PM'),
        ('20:30', '8:30 PM'),
    ]

    movie_slug = models.SlugField(max_length=150)
    movie_title = models.CharField(max_length=150)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='bookings',
    )
    show_date = models.DateField()
    show_time = models.CharField(max_length=5, choices=SHOW_TIMES)
    screening = models.ForeignKey(
        Screening,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='bookings',
    )
    promo_code = models.ForeignKey(
        PromoCode,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='bookings',
    )
    promo_code_text = models.CharField(max_length=40, blank=True)
    discount_percent = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=0,
    )
    discount_amount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=0,
    )
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f'{self.movie_title} - {self.show_date} {self.show_time}'


class BookingPayment(models.Model):
    booking = models.OneToOneField(
        Booking,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='payment',
    )
    booking_reference = models.PositiveIntegerField()
    customer_name = models.CharField(max_length=150)
    movie_title = models.CharField(max_length=150)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    paid_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-paid_at', '-pk']

    def __str__(self):
        return f'Booking #{self.booking_reference} · ₹{self.amount:.2f}'


class BookingSeat(models.Model):
    booking = models.ForeignKey(Booking, on_delete=models.CASCADE, related_name='seats')
    screening = models.ForeignKey(
        Screening,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='booked_seats',
    )
    movie_slug = models.SlugField(max_length=150)
    show_date = models.DateField()
    show_time = models.CharField(max_length=5, choices=Booking.SHOW_TIMES)
    seat_number = models.CharField(max_length=3)
    fare = models.DecimalField(max_digits=7, decimal_places=2)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['screening', 'seat_number'],
                name='unique_screening_seat',
            ),
        ]

    def __str__(self):
        return f'{self.movie_slug} {self.show_date} {self.show_time} - {self.seat_number}'


class RegistrationProfile(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='profile',
    )
    full_name = models.CharField(max_length=150)
    email = models.EmailField(unique=True)
    mobile_number = models.CharField(
        max_length=20,
        validators=[
            RegexValidator(
                regex=r'^\+?[0-9][0-9\s()-]{6,19}$',
                message='Enter a valid mobile number.',
            ),
        ],
    )
    locality = models.CharField(max_length=150)
    city = models.CharField(max_length=100)
    pincode = models.CharField(
        max_length=12,
        validators=[
            RegexValidator(
                regex=r'^[A-Za-z0-9][A-Za-z0-9 -]{2,11}$',
                message='Enter a valid postal code.',
            ),
        ],
    )

    def __str__(self):
        return self.full_name
