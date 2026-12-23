from django.db import migrations


MOVIES = [
    {
        'slug': 'the-k2',
        'title': 'The K2',
        'genre': 'K-Drama · Action · Thriller',
        'year': 2016,
        'duration': '16 episodes',
        'poster': 'https://static.tvmaze.com/uploads/images/original_untouched/76/190578.jpg',
        'description': 'A former mercenary becomes a bodyguard and is drawn into a dangerous world of political intrigue.',
        'leads': 'Ji Chang-wook, Im Yoon-ah',
        'cast': 'Ji Chang-wook, Im Yoon-ah, Song Yoon-ah, Jo Sung-ha, Kim Kap-soo',
    },
    {
        'slug': 'hometown-cha-cha-cha',
        'title': 'Hometown Cha-Cha-Cha',
        'genre': 'K-Drama · Romance · Comedy',
        'year': 2021,
        'duration': '16 episodes',
        'poster': 'https://static.tvmaze.com/uploads/images/original_untouched/609/1523777.jpg',
        'description': 'A big-city dentist opens a clinic in a seaside village and finds an unexpected sense of community and romance.',
        'leads': 'Shin Min-a, Kim Seon-ho',
        'cast': 'Shin Min-a, Kim Seon-ho, Lee Sang-yi, Gong Min-jeung, In Gyo-jin',
    },
    {
        'slug': '3-idiots',
        'title': '3 Idiots',
        'genre': 'Bollywood · Comedy · Drama',
        'year': 2009,
        'duration': '2h 50m',
        'poster': 'https://image.tmdb.org/t/p/w500/66A9MqXOyVFCssoloscw79z8Tew.jpg',
        'description': 'Three engineering students challenge the pressure of college life and follow their own paths to success.',
        'leads': 'Aamir Khan, R. Madhavan, Sharman Joshi',
        'cast': 'Aamir Khan, R. Madhavan, Sharman Joshi, Kareena Kapoor Khan, Boman Irani',
    },
    {
        'slug': 'dangal',
        'title': 'Dangal',
        'genre': 'Bollywood · Drama · Sport',
        'year': 2016,
        'duration': '2h 41m',
        'poster': 'https://image.tmdb.org/t/p/w500/u7kuUaySqXBVAtqEl9vkTkAzHV9.jpg',
        'description': 'A former wrestler trains his daughters to compete in wrestling and pursue their dreams.',
        'leads': 'Aamir Khan, Fatima Sana Shaikh, Sanya Malhotra',
        'cast': 'Aamir Khan, Fatima Sana Shaikh, Sanya Malhotra, Sakshi Tanwar, Zaira Wasim',
    },
    {
        'slug': 'dilwale-dulhania-le-jayenge',
        'title': 'Dilwale Dulhania Le Jayenge',
        'genre': 'Bollywood · Romance · Drama',
        'year': 1995,
        'duration': '3h 10m',
        'poster': 'https://image.tmdb.org/t/p/w500/2CAL2433ZeIihfX1Hb2139CX0pW.jpg',
        'description': 'Two young people meet while travelling through Europe and must win over their families to be together.',
        'leads': 'Shah Rukh Khan, Kajol',
        'cast': 'Shah Rukh Khan, Kajol, Amrish Puri, Farida Jalal, Anupam Kher',
    },
    {
        'slug': 'pathaan',
        'title': 'Pathaan',
        'genre': 'Bollywood · Action · Thriller',
        'year': 2023,
        'duration': '2h 26m',
        'poster': 'https://image.tmdb.org/t/p/w500/arf00BkwvXo0CFKbaD9OpqdE4Nu.jpg',
        'description': 'An exiled agent returns to stop a dangerous mercenary group from carrying out a devastating attack.',
        'leads': 'Shah Rukh Khan, Deepika Padukone, John Abraham',
        'cast': 'Shah Rukh Khan, Deepika Padukone, John Abraham, Dimple Kapadia, Ashutosh Rana',
    },
    {
        'slug': 'dune-part-two',
        'title': 'Dune: Part Two',
        'genre': 'Sci-Fi · Adventure',
        'year': 2024,
        'duration': '2h 46m',
        'poster': 'https://image.tmdb.org/t/p/w500/1pdfLvkbY9ohJlCjQH2CZjjYVvJ.jpg',
        'description': 'Paul Atreides unites with Chani and the Fremen while seeking revenge against the conspirators who destroyed his family.',
        'leads': 'Timothée Chalamet, Zendaya',
        'cast': 'Timothée Chalamet, Zendaya, Rebecca Ferguson, Javier Bardem, Josh Brolin, Austin Butler',
    },
    {
        'slug': 'the-batman',
        'title': 'The Batman',
        'genre': 'Action · Crime',
        'year': 2022,
        'duration': '2h 56m',
        'poster': 'https://image.tmdb.org/t/p/w500/74xTEgt7R36Fpooo50r9T25onhq.jpg',
        'description': 'Batman ventures into Gotham City’s underworld when a sadistic killer leaves behind a trail of cryptic clues.',
        'leads': 'Robert Pattinson, Zoë Kravitz',
        'cast': 'Robert Pattinson, Zoë Kravitz, Paul Dano, Jeffrey Wright, Colin Farrell, Andy Serkis',
    },
    {
        'slug': 'interstellar',
        'title': 'Interstellar',
        'genre': 'Sci-Fi · Drama',
        'year': 2014,
        'duration': '2h 49m',
        'poster': 'https://image.tmdb.org/t/p/w500/gEU2QniE6E77NI6lCU6MxlNBvIx.jpg',
        'description': 'A team of explorers travels beyond this galaxy to discover whether mankind has a future among the stars.',
        'leads': 'Matthew McConaughey, Anne Hathaway',
        'cast': 'Matthew McConaughey, Anne Hathaway, Jessica Chastain, Michael Caine, Mackenzie Foy',
    },
    {
        'slug': 'joker',
        'title': 'Joker',
        'genre': 'Crime · Drama',
        'year': 2019,
        'duration': '2h 2m',
        'poster': 'https://image.tmdb.org/t/p/w500/udDclJoHjfjb8Ekgsd4FDteOkCU.jpg',
        'description': 'In Gotham, a struggling comedian is pushed to the margins and begins a journey that changes the city forever.',
        'leads': 'Joaquin Phoenix',
        'cast': 'Joaquin Phoenix, Robert De Niro, Zazie Beetz, Frances Conroy, Brett Cullen',
    },
    {
        'slug': 'avengers-endgame',
        'title': 'Avengers: Endgame',
        'genre': 'Action · Adventure',
        'year': 2019,
        'duration': '3h 1m',
        'poster': 'https://image.tmdb.org/t/p/w500/or06FN3Dka5tukK1e9sl16pB3iy.jpg',
        'description': 'The remaining Avengers assemble once more to undo the devastation caused by Thanos.',
        'leads': 'Robert Downey Jr., Chris Evans, Mark Ruffalo, Chris Hemsworth',
        'cast': 'Robert Downey Jr., Chris Evans, Mark Ruffalo, Chris Hemsworth, Scarlett Johansson, Jeremy Renner',
    },
    {
        'slug': 'spider-man-into-the-spider-verse',
        'title': 'Spider-Man: Into the Spider-Verse',
        'genre': 'Animation · Action',
        'year': 2018,
        'duration': '1h 57m',
        'poster': 'https://image.tmdb.org/t/p/w500/iiZZdoQBEYBv6id8su7ImL0oCbD.jpg',
        'description': 'Teenager Miles Morales becomes Spider-Man and meets a team of heroes from other dimensions.',
        'leads': 'Shameik Moore, Hailee Steinfeld, Jake Johnson',
        'cast': 'Shameik Moore, Hailee Steinfeld, Jake Johnson, Mahershala Ali, Brian Tyree Henry',
    },
]


def seed_movies(apps, schema_editor):
    Movie = apps.get_model('bookshow', 'Movie')
    for sort_order, movie_data in enumerate(MOVIES, start=1):
        Movie.objects.get_or_create(
            slug=movie_data['slug'],
            defaults={**movie_data, 'sort_order': sort_order},
        )


class Migration(migrations.Migration):

    dependencies = [
        ('bookshow', '0004_movie'),
    ]

    operations = [
        migrations.RunPython(seed_movies, migrations.RunPython.noop),
    ]
