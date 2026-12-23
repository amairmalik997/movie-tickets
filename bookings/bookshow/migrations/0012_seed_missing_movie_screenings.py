from datetime import time, timedelta

from django.db import migrations
from django.db.models import Q
from django.utils import timezone


THEATERS = [
    ('CineSpot Central', 'Central District'),
    ('CineSpot Downtown', 'Downtown'),
    ('CineSpot Riverside', 'Riverside District'),
]
SHOW_TIMES = [
    time(10, 0),
    time(13, 30),
    time(17, 0),
    time(20, 30),
]
SCHEDULE_DAYS = 7
SCREENS_PER_THEATER = 5


def seed_missing_movie_screenings(apps, schema_editor):
    Movie = apps.get_model('bookshow', 'Movie')
    Theater = apps.get_model('bookshow', 'Theater')
    Screening = apps.get_model('bookshow', 'Screening')

    now = timezone.localtime()
    upcoming_screenings = Screening.objects.filter(
        is_active=True,
    ).filter(
        Q(show_date__gt=now.date())
        | Q(show_date=now.date(), show_time__gte=now.time())
    )
    movies_without_shows = [
        movie for movie in Movie.objects.order_by('pk')
        if not upcoming_screenings.filter(movie_id=movie.pk).exists()
    ]
    if not movies_without_shows:
        return

    theaters = [
        Theater.objects.get_or_create(name=name, location=location)[0]
        for name, location in THEATERS
    ]
    first_show_date = timezone.localdate() + timedelta(days=1)

    for day_offset in range(SCHEDULE_DAYS):
        show_date = first_show_date + timedelta(days=day_offset)
        for show_time in SHOW_TIMES:
            occupied_slots = set(
                Screening.objects.filter(
                    show_date=show_date,
                    show_time=show_time,
                ).values_list('theater_id', 'screen_name')
            )
            available_slots = [
                (theater.pk, f'Screen {screen_number}')
                for theater in theaters
                for screen_number in range(1, SCREENS_PER_THEATER + 1)
                if (theater.pk, f'Screen {screen_number}') not in occupied_slots
            ]

            for movie in movies_without_shows:
                if not available_slots:
                    raise RuntimeError(
                        f'No theater screens available for {movie.title} '
                        f'on {show_date} at {show_time}.'
                    )
                theater_id, screen_name = available_slots.pop(0)
                Screening.objects.create(
                    movie_id=movie.pk,
                    theater_id=theater_id,
                    screen_name=screen_name,
                    show_date=show_date,
                    show_time=show_time,
                    is_active=True,
                )


class Migration(migrations.Migration):

    dependencies = [
        ('bookshow', '0011_bookingpayment'),
    ]

    operations = [
        migrations.RunPython(
            seed_missing_movie_screenings,
            migrations.RunPython.noop,
        ),
    ]
