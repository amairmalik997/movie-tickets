from datetime import time, timedelta

from django.db import migrations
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


def seed_upcoming_screenings(apps, schema_editor):
    Movie = apps.get_model('bookshow', 'Movie')
    Theater = apps.get_model('bookshow', 'Theater')
    Screening = apps.get_model('bookshow', 'Screening')

    theaters = [
        Theater.objects.get_or_create(name=name, location=location)[0]
        for name, location in THEATERS
    ]
    movies = list(Movie.objects.order_by('pk'))
    first_show_date = timezone.localdate() + timedelta(days=1)

    for day_offset in range(SCHEDULE_DAYS):
        show_date = first_show_date + timedelta(days=day_offset)
        for time_index, show_time in enumerate(SHOW_TIMES):
            for movie_index, movie in enumerate(movies):
                slot_index = time_index * len(movies) + movie_index
                theater = theaters[slot_index % len(theaters)]
                screen_number = (
                    slot_index // len(theaters)
                ) % SCREENS_PER_THEATER + 1
                Screening.objects.get_or_create(
                    theater=theater,
                    screen_name=f'Screen {screen_number}',
                    show_date=show_date,
                    show_time=show_time,
                    defaults={'movie': movie, 'is_active': True},
                )


class Migration(migrations.Migration):

    dependencies = [
        ('bookshow', '0006_screening_theater_and_more'),
    ]

    operations = [
        migrations.RunPython(
            seed_upcoming_screenings,
            migrations.RunPython.noop,
        ),
    ]
