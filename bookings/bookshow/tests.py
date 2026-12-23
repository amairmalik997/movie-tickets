from datetime import timedelta
from decimal import Decimal
from urllib.parse import urlencode

from django.test import TestCase
from django.contrib.auth import get_user_model
from django.urls import reverse
from django.utils import timezone

from .models import Booking, BookingPayment, BookingSeat, Movie, PromoCode, RegistrationProfile, Screening, Theater


class MoviePagesTests(TestCase):
    def create_screening(self, movie_slug='the-batman', show_date=None):
        theater, _ = Theater.objects.get_or_create(
            name='CineSpot Central',
            location='Downtown',
        )
        return Screening.objects.create(
            movie=Movie.objects.get(slug=movie_slug),
            theater=theater,
            screen_name='Screen 1',
            show_date=show_date or timezone.localdate() + timedelta(days=1),
            show_time='17:00',
        )

    def log_in_test_user(self):
        user = get_user_model().objects.create_user(
            username='existinguser',
            password='SafePass123!x',
        )
        RegistrationProfile.objects.create(
            user=user,
            full_name='Existing User',
            email='existinguser@example.com',
            mobile_number='+1 555 123 4567',
            locality='Central District',
            city='Springfield',
            pincode='12345',
        )
        self.client.force_login(user)

    def test_upcoming_screenings_are_seeded_for_every_movie(self):
        show_date = timezone.localdate() + timedelta(days=1)

        for movie in Movie.objects.all():
            with self.subTest(movie=movie.title):
                show_times = set(
                    Screening.objects.filter(
                        movie=movie,
                        show_date=show_date,
                        is_active=True,
                    ).values_list('show_time', flat=True)
                )
                self.assertEqual(len(show_times), 4)

    def test_homepage_shows_movie_cards_and_sticky_nav(self):
        response = self.client.get(reverse('home'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Dune: Part Two')
        self.assertNotContains(response, 'View more')
        self.assertContains(response, 'Login')
        self.assertContains(response, 'Register')
        self.assertNotContains(response, '>About</a>')

    def test_search_filters_movies(self):
        response = self.client.get(reverse('home'), {'q': 'Interstellar'})

        self.assertContains(response, 'Interstellar')
        self.assertNotContains(response, 'Dune: Part Two')

    def test_superuser_can_delete_movie_with_screenings_from_homepage(self):
        admin_user = get_user_model().objects.create_superuser(
            username='deleteadmin',
            password='SafePass123!x',
        )
        self.client.force_login(admin_user)
        movie = Movie.objects.get(slug='the-batman')
        screening = self.create_screening(movie.slug)

        response = self.client.post(
            reverse('admin_movie_delete', args=[movie.pk]),
            {'next': reverse('home')},
            follow=True,
        )

        self.assertEqual(response.status_code, 200)
        self.assertFalse(Movie.objects.filter(pk=movie.pk).exists())
        self.assertFalse(Screening.objects.filter(pk=screening.pk).exists())

    def test_bollywood_movies_are_listed_and_searchable(self):
        response = self.client.get(reverse('home'), {'q': 'Bollywood'})

        self.assertContains(response, '3 Idiots')
        self.assertContains(response, 'Dangal')
        self.assertContains(response, 'Dilwale Dulhania Le Jayenge')
        self.assertContains(response, 'Pathaan')
        self.assertNotContains(response, 'Interstellar')

    def test_admin_can_add_movie_and_details_appear_on_site(self):
        admin_user = get_user_model().objects.create_superuser(
            username='movieadmin',
            password='SafePass123!x',
        )
        self.client.force_login(admin_user)

        response = self.client.post(
            reverse('admin:bookshow_movie_add'),
            {
                'slug': 'new-release',
                'title': 'New Release',
                'genre': 'Drama',
                'year': '2026',
                'duration': '2h 10m',
                'poster': 'https://example.com/poster.jpg',
                'description': 'A newly added film.',
                'leads': 'Lead One, Lead Two',
                'cast': 'Actor One, Actor Two',
                'sort_order': '1000',
                '_save': 'Save',
            },
            follow=True,
        )

        self.assertEqual(response.status_code, 200)
        movie = Movie.objects.get(slug='new-release')
        self.assertEqual(movie.title, 'New Release')
        self.assertContains(self.client.get(reverse('home')), 'New Release')
        detail = self.client.get(reverse('movie_detail', args=[movie.slug]))
        self.assertContains(detail, 'A newly added film.')
        self.assertContains(detail, 'Lead One, Lead Two')
        self.assertContains(detail, 'Actor One, Actor Two')

        response = self.client.post(
            reverse('admin:bookshow_movie_change', args=[movie.pk]),
            {
                'slug': 'new-release',
                'title': 'New Release',
                'genre': 'Drama',
                'year': '2026',
                'duration': '2h 10m',
                'poster': 'https://example.com/poster.jpg',
                'description': 'Updated film details.',
                'leads': 'Lead One, Lead Two',
                'cast': 'Actor One, Actor Two',
                'sort_order': '1000',
                '_save': 'Save',
            },
            follow=True,
        )
        self.assertEqual(response.status_code, 200)
        movie.refresh_from_db()
        self.assertEqual(movie.description, 'Updated film details.')

        response = self.client.post(
            reverse('admin:bookshow_movie_delete', args=[movie.pk]),
            {'post': 'yes'},
            follow=True,
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Movie.objects.filter(pk=movie.pk).exists())
        self.assertNotContains(self.client.get(reverse('home')), 'New Release')
        self.assertEqual(
            self.client.get(reverse('movie_detail', args=['new-release'])).status_code,
            404,
        )

    def test_admin_controls_theaters_and_public_movie_screenings(self):
        admin_user = get_user_model().objects.create_superuser(
            username='scheduleadmin',
            password='SafePass123!x',
        )
        self.client.force_login(admin_user)
        movie = Movie.objects.get(slug='the-batman')
        show_date = timezone.localdate() + timedelta(days=2)

        response = self.client.post(
            reverse('admin:bookshow_theater_add'),
            {'name': 'Riverside Cinema', 'location': 'West End', '_save': 'Save'},
            follow=True,
        )

        self.assertEqual(response.status_code, 200)
        theater = Theater.objects.get(name='Riverside Cinema')
        response = self.client.post(
            reverse('admin:bookshow_screening_add'),
            {
                'movie': movie.pk,
                'theater': theater.pk,
                'screen_name': 'Screen 2',
                'show_date': show_date.isoformat(),
                'show_time': '17:00',
                'is_active': 'on',
                '_save': 'Save',
            },
            follow=True,
        )

        self.assertEqual(response.status_code, 200)
        screening = Screening.objects.get(movie=movie, theater=theater)
        detail = self.client.get(reverse('movie_detail', args=[movie.slug]))
        self.assertNotContains(detail, 'Upcoming showtimes')
        self.assertNotContains(detail, 'Riverside Cinema')
        self.assertContains(detail, 'Book tickets')
        booking_page = self.client.get(
            reverse('book_ticket', args=[movie.slug]),
            {'date': show_date.isoformat()},
        )
        self.assertContains(booking_page, f'value="{screening.pk}"')
        self.assertContains(booking_page, show_date.strftime('%b'))
        self.assertContains(booking_page, '5:00 PM')
        self.assertContains(booking_page, 'Choose a theater and showtime')
        self.assertContains(booking_page, '<select id="id_screening"')
        self.assertContains(booking_page, '<optgroup label="Riverside Cinema · West End">')
        self.assertContains(booking_page, 'Continue to seats')

        self.client.post(
            reverse('admin:bookshow_screening_change', args=[screening.pk]),
            {
                'movie': movie.pk,
                'theater': theater.pk,
                'screen_name': 'Screen 2',
                'show_date': show_date.isoformat(),
                'show_time': '17:00',
                '_save': 'Save',
            },
            follow=True,
        )
        screening.refresh_from_db()
        self.assertFalse(screening.is_active)
        self.assertNotContains(
            self.client.get(reverse('movie_detail', args=[movie.slug])),
            'Riverside Cinema',
        )

    def test_k_dramas_are_listed_searchable_and_have_detail_pages(self):
        response = self.client.get(reverse('home'), {'q': 'K-Drama'})

        self.assertContains(response, 'The K2')
        self.assertContains(response, 'Hometown Cha-Cha-Cha')
        self.assertNotContains(response, 'Dangal')
        self.log_in_test_user()
        self.assertContains(
            self.client.get(reverse('movie_detail', args=['the-k2'])),
            '16 episodes',
        )

    def test_movie_detail_and_unknown_slug(self):
        self.log_in_test_user()
        self.create_screening()
        response = self.client.get(reverse('movie_detail', args=['the-batman']))
        self.assertContains(response, 'The Batman')
        self.assertContains(response, 'Robert Pattinson')
        self.assertContains(response, 'Book tickets')
        self.assertNotContains(response, 'Upcoming showtimes')
        self.assertNotContains(response, 'CineSpot Central')
        self.assertContains(response, reverse('book_ticket', args=['the-batman']))

        missing = self.client.get(reverse('movie_detail', args=['not-a-movie']))
        self.assertEqual(missing.status_code, 404)

    def test_profile_displays_registration_details_and_history_link(self):
        self.log_in_test_user()

        response = self.client.get(reverse('profile'))

        self.assertContains(response, 'existinguser')
        self.assertContains(response, 'Existing User')
        self.assertContains(response, 'existinguser@example.com')
        self.assertContains(response, '+1 555 123 4567')
        self.assertContains(response, 'Central District')
        self.assertContains(response, 'Springfield')
        self.assertContains(response, '12345')
        self.assertContains(response, 'Booking history')
        self.assertContains(
            response,
            f'href="{reverse("profile")}"',
        )

    def test_user_can_edit_profile_details(self):
        self.log_in_test_user()
        response = self.client.post(
            reverse('profile'),
            {
                'username': 'updateduser',
                'full_name': 'Updated User',
                'email': 'updated@example.com',
                'mobile_number': '+1 555 000 1111',
                'locality': 'North District',
                'city': 'Shelbyville',
                'pincode': '23456',
            },
            follow=True,
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Your profile has been updated.')
        user = get_user_model().objects.get(pk=self.client.session['_auth_user_id'])
        profile = RegistrationProfile.objects.get(user=user)
        self.assertEqual(user.username, 'updateduser')
        self.assertEqual(user.email, 'updated@example.com')
        self.assertEqual(profile.full_name, 'Updated User')
        self.assertEqual(profile.email, 'updated@example.com')
        self.assertEqual(profile.mobile_number, '+1 555 000 1111')
        self.assertEqual(profile.locality, 'North District')
        self.assertEqual(profile.city, 'Shelbyville')
        self.assertEqual(profile.pincode, '23456')

    def test_user_without_profile_can_create_one(self):
        user = get_user_model().objects.create_user(
            username='newprofileuser',
            email='newprofile@example.com',
            password='SafePass123!x',
        )
        self.client.force_login(user)

        response = self.client.post(
            reverse('profile'),
            {
                'username': 'newprofileuser',
                'full_name': 'New Profile User',
                'email': 'newprofile@example.com',
                'mobile_number': '+1 555 222 3333',
                'locality': 'West District',
                'city': 'Springfield',
                'pincode': '34567',
            },
            follow=True,
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Your profile has been updated.')
        profile = RegistrationProfile.objects.get(user=user)
        self.assertEqual(profile.full_name, 'New Profile User')

    def test_booking_history_shows_users_movies_seats_and_fares_only(self):
        self.log_in_test_user()
        user = get_user_model().objects.get(username='existinguser')
        show_date = timezone.localdate() + timedelta(days=1)
        booking = Booking.objects.create(
            movie_slug='the-batman',
            movie_title='The Batman',
            user=user,
            show_date=show_date,
            show_time='17:00',
        )
        BookingSeat.objects.create(
            booking=booking,
            movie_slug='the-batman',
            show_date=show_date,
            show_time='17:00',
            seat_number='A1',
            fare=Decimal('180.00'),
        )
        BookingSeat.objects.create(
            booking=booking,
            movie_slug='the-batman',
            show_date=show_date,
            show_time='17:00',
            seat_number='C2',
            fare=Decimal('250.00'),
        )
        other_user = get_user_model().objects.create_user(
            username='anotheruser',
            password='SafePass123!x',
        )
        Booking.objects.create(
            movie_slug='interstellar',
            movie_title='Private booking',
            user=other_user,
            show_date=show_date,
            show_time='20:30',
        )

        response = self.client.get(reverse('booking_history'))

        self.assertContains(response, 'The Batman')
        self.assertContains(response, 'A1')
        self.assertContains(response, 'C2')
        self.assertContains(response, '₹180.00')
        self.assertContains(response, '₹250.00')
        self.assertContains(response, '₹430.00')
        self.assertContains(response, '5:00 PM')
        self.assertContains(response, f'#{booking.pk}')
        self.assertNotContains(response, 'Private booking')

    def test_promo_code_applies_to_selected_screening_and_can_be_removed(self):
        self.log_in_test_user()
        user = get_user_model().objects.get(username='existinguser')
        movie = Movie.objects.get(slug='the-batman')
        theater = Theater.objects.create(name='Promo Cinema', location='Promo District')
        show_date = timezone.localdate() + timedelta(days=10)
        screening = Screening.objects.create(
            movie=movie,
            theater=theater,
            screen_name='Promo Screen',
            show_date=show_date,
            show_time='17:00',
        )
        other_theater = Theater.objects.create(name='Second Promo Cinema', location='Second District')
        other_screening = Screening.objects.create(
            movie=movie,
            theater=other_theater,
            screen_name='Screen 2',
            show_date=show_date + timedelta(days=1),
            show_time='20:30',
        )
        booking = Booking.objects.create(
            movie_slug=movie.slug,
            movie_title=movie.title,
            user=user,
            show_date=show_date,
            show_time='17:00',
            screening=screening,
        )
        BookingSeat.objects.create(
            booking=booking,
            screening=screening,
            movie_slug=movie.slug,
            show_date=show_date,
            show_time='17:00',
            seat_number='A1',
            fare=Decimal('180.00'),
        )
        BookingSeat.objects.create(
            booking=booking,
            screening=screening,
            movie_slug=movie.slug,
            show_date=show_date,
            show_time='17:00',
            seat_number='C1',
            fare=Decimal('250.00'),
        )
        promo = PromoCode.objects.create(
            code='batman20',
            movie=movie,
            discount_percent=Decimal('20.00'),
        )
        promo.screenings.add(screening, other_screening)
        self.assertEqual(promo.screenings.count(), 2)
        summary_url = reverse('ticket_summary', args=[booking.pk])

        response = self.client.post(
            summary_url,
            {'promo_action': 'apply', 'promo_code': 'batman20'},
        )

        self.assertRedirects(response, summary_url)
        booking.refresh_from_db()
        self.assertEqual(booking.promo_code, promo)
        self.assertEqual(booking.promo_code_text, 'BATMAN20')
        self.assertEqual(booking.discount_percent, Decimal('20.00'))
        self.assertEqual(booking.discount_amount, Decimal('86.00'))
        summary = self.client.get(summary_url)
        self.assertContains(summary, 'BATMAN20')
        self.assertContains(summary, '− ₹86.00')
        self.assertContains(summary, '₹344.00')
        self.assertContains(summary, f'Pay ₹344.00')

        other_booking = Booking.objects.create(
            movie_slug=movie.slug,
            movie_title=movie.title,
            user=user,
            show_date=other_screening.show_date,
            show_time='20:30',
            screening=other_screening,
        )
        BookingSeat.objects.create(
            booking=other_booking,
            screening=other_screening,
            movie_slug=movie.slug,
            show_date=other_screening.show_date,
            show_time='20:30',
            seat_number='A2',
            fare=Decimal('180.00'),
        )
        self.client.post(
            reverse('ticket_summary', args=[other_booking.pk]),
            {'promo_action': 'apply', 'promo_code': 'batman20'},
        )
        other_booking.refresh_from_db()
        self.assertEqual(other_booking.promo_code, promo)
        self.assertEqual(other_booking.discount_amount, Decimal('36.00'))

        self.client.post(summary_url, {'promo_action': 'remove'})
        booking.refresh_from_db()
        self.assertIsNone(booking.promo_code)
        self.assertEqual(booking.promo_code_text, '')
        self.assertEqual(booking.discount_amount, Decimal('0.00'))

    def test_multiple_movie_codes_can_have_different_minimum_fares(self):
        self.log_in_test_user()
        user = get_user_model().objects.get(username='existinguser')
        movie = Movie.objects.get(slug='the-batman')
        theater = Theater.objects.create(name='Threshold Cinema', location='Threshold District')
        show_date = timezone.localdate() + timedelta(days=10)
        screening = Screening.objects.create(
            movie=movie,
            theater=theater,
            screen_name='Screen 1',
            show_date=show_date,
            show_time='17:00',
        )
        ten_percent = PromoCode.objects.create(
            code='BATMAN10',
            movie=movie,
            discount_percent=Decimal('10.00'),
            minimum_fare=Decimal('0.00'),
        )
        ten_percent.screenings.add(screening)
        fifty_percent = PromoCode.objects.create(
            code='BATMAN50',
            movie=movie,
            discount_percent=Decimal('50.00'),
            minimum_fare=Decimal('1500.00'),
        )
        fifty_percent.screenings.add(screening)

        def create_booking(seat_numbers, fare):
            booking = Booking.objects.create(
                movie_slug=movie.slug,
                movie_title=movie.title,
                user=user,
                show_date=show_date,
                show_time='17:00',
                screening=screening,
            )
            BookingSeat.objects.bulk_create([
                BookingSeat(
                    booking=booking,
                    screening=screening,
                    movie_slug=movie.slug,
                    show_date=show_date,
                    show_time='17:00',
                    seat_number=seat_number,
                    fare=Decimal(fare),
                )
                for seat_number in seat_numbers
            ])
            return booking

        below_threshold = create_booking(['A1', 'A2', 'A3'], '250.00')
        below_url = reverse('ticket_summary', args=[below_threshold.pk])
        rejected = self.client.post(
            below_url,
            {'promo_action': 'apply', 'promo_code': 'BATMAN50'},
            follow=True,
        )
        self.assertContains(rejected, 'requires a minimum ticket total of ₹1500.00')
        below_threshold.refresh_from_db()
        self.assertFalse(below_threshold.promo_code_text)

        accepted_low_code = self.client.post(
            below_url,
            {'promo_action': 'apply', 'promo_code': 'BATMAN10'},
        )
        self.assertEqual(accepted_low_code.status_code, 302)
        below_threshold.refresh_from_db()
        self.assertEqual(below_threshold.promo_code, ten_percent)
        self.assertEqual(below_threshold.discount_amount, Decimal('75.00'))

        threshold_booking = create_booking(
            ['B1', 'B2', 'B3', 'B4', 'B5', 'B6'],
            '250.00',
        )
        threshold_url = reverse('ticket_summary', args=[threshold_booking.pk])
        accepted_high_code = self.client.post(
            threshold_url,
            {'promo_action': 'apply', 'promo_code': 'BATMAN50'},
        )
        self.assertEqual(accepted_high_code.status_code, 302)
        threshold_booking.refresh_from_db()
        self.assertEqual(threshold_booking.promo_code, fifty_percent)
        self.assertEqual(threshold_booking.discount_amount, Decimal('750.00'))

    def test_promo_code_is_rejected_for_unselected_date_or_theater(self):
        self.log_in_test_user()
        user = get_user_model().objects.get(username='existinguser')
        movie = Movie.objects.get(slug='the-batman')
        theater = Theater.objects.create(name='Promo Cinema', location='Promo District')
        other_theater = Theater.objects.create(name='Other Promo Cinema', location='Other District')
        first_date = timezone.localdate() + timedelta(days=10)
        first_screening = Screening.objects.create(
            movie=movie,
            theater=theater,
            screen_name='Promo Screen',
            show_date=first_date,
            show_time='17:00',
        )
        other_date_screening = Screening.objects.create(
            movie=movie,
            theater=theater,
            screen_name='Promo Screen',
            show_date=first_date + timedelta(days=1),
            show_time='17:00',
        )
        other_theater_screening = Screening.objects.create(
            movie=movie,
            theater=other_theater,
            screen_name='Promo Screen',
            show_date=first_date,
            show_time='17:00',
        )
        promo = PromoCode.objects.create(
            code='specificshow',
            movie=movie,
            discount_percent=Decimal('15.00'),
        )
        promo.screenings.add(first_screening)

        for screening in (other_date_screening, other_theater_screening):
            booking = Booking.objects.create(
                movie_slug=movie.slug,
                movie_title=movie.title,
                user=user,
                show_date=screening.show_date,
                show_time='17:00',
                screening=screening,
            )
            response = self.client.post(
                reverse('ticket_summary', args=[booking.pk]),
                {'promo_action': 'apply', 'promo_code': promo.code},
                follow=True,
            )
            self.assertContains(response, 'does not apply to this movie, theater, and showtime')
            booking.refresh_from_db()
            self.assertFalse(booking.promo_code_text)

    def test_superuser_can_manage_promo_codes_for_matching_screenings(self):
        admin_user = get_user_model().objects.create_superuser(
            username='promo-admin',
            password='SafePass123!x',
        )
        self.client.force_login(admin_user)
        movie = Movie.objects.get(slug='the-batman')
        theater = Theater.objects.create(name='Promo Cinema', location='Promo District')
        other_theater = Theater.objects.create(name='Other Promo Cinema', location='Other District')
        other_movie = Movie.objects.get(slug='interstellar')
        show_date = timezone.localdate() + timedelta(days=10)
        screening = Screening.objects.create(
            movie=movie,
            theater=theater,
            screen_name='Promo Screen',
            show_date=show_date,
            show_time='17:00',
        )
        mismatched_screening = Screening.objects.create(
            movie=movie,
            theater=other_theater,
            screen_name='Promo Screen',
            show_date=show_date,
            show_time='17:00',
        )
        add_url = reverse('admin_promo_code_add')
        valid_data = {
            'code': 'selectshow',
            'movie': movie.pk,
            'screenings': [screening.pk],
            'discount_percent': '12.50',
            'minimum_fare': '0',
            'is_active': 'on',
        }

        response = self.client.post(add_url, valid_data, follow=True)

        self.assertEqual(response.status_code, 200)
        promo = PromoCode.objects.get(code='SELECTSHOW')
        self.assertEqual(list(promo.screenings.all()), [screening])

        invalid_data = dict(valid_data)
        invalid_data['code'] = 'wrongmovie'
        invalid_data['movie'] = other_movie.pk
        invalid_data['screenings'] = [mismatched_screening.pk]
        form_response = self.client.get(add_url)
        self.assertContains(form_response, 'type="checkbox"')
        self.assertGreater(form_response.content.count(b'type="checkbox"'), 1)
        self.assertContains(form_response, f'data-movie-id="{movie.pk}"')
        self.assertContains(form_response, f'data-theater-id="{theater.pk}"')
        self.assertContains(form_response, 'function filterScreenings()')
        self.assertContains(form_response, 'Only screenings matching the selected movie')

        response = self.client.post(add_url, invalid_data)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Every selected screening must match the chosen movie.')
        self.assertFalse(PromoCode.objects.filter(code='WRONGMOVIE').exists())

    def test_superuser_can_create_multiple_promo_codes_at_once(self):
        admin_user = get_user_model().objects.create_superuser(
            username='bulk-promo-admin',
            password='SafePass123!x',
        )
        self.client.force_login(admin_user)
        batman = Movie.objects.get(slug='the-batman')
        interstellar = Movie.objects.get(slug='interstellar')
        first_theater = Theater.objects.create(name='Bulk Cinema One', location='North')
        second_theater = Theater.objects.create(name='Bulk Cinema Two', location='South')
        show_date = timezone.localdate() + timedelta(days=12)
        batman_first = Screening.objects.create(
            movie=batman,
            theater=first_theater,
            screen_name='Screen 1',
            show_date=show_date,
            show_time='17:00',
        )
        batman_second = Screening.objects.create(
            movie=batman,
            theater=second_theater,
            screen_name='Screen 2',
            show_date=show_date + timedelta(days=1),
            show_time='20:30',
        )
        interstellar_show = Screening.objects.create(
            movie=interstellar,
            theater=second_theater,
            screen_name='Screen 1',
            show_date=show_date,
            show_time='13:30',
        )
        bulk_url = reverse('admin_promo_code_bulk_add')
        response = self.client.post(
            bulk_url,
            {
                'form-TOTAL_FORMS': '3',
                'form-INITIAL_FORMS': '0',
                'form-MIN_NUM_FORMS': '0',
                'form-MAX_NUM_FORMS': '1000',
                'form-0-code': 'BATMAN20',
                'form-0-movie': str(batman.pk),
                'form-0-screenings': [str(batman_first.pk), str(batman_second.pk)],
                'form-0-discount_percent': '20',
                'form-0-minimum_fare': '0',
                'form-0-is_active': 'on',
                'form-1-code': 'BATMAN50',
                'form-1-movie': str(batman.pk),
                'form-1-screenings': [str(batman_first.pk)],
                'form-1-discount_percent': '50',
                'form-1-minimum_fare': '1500',
                'form-1-is_active': 'on',
                'form-2-code': 'SPACE15',
                'form-2-movie': str(interstellar.pk),
                'form-2-screenings': [str(interstellar_show.pk)],
                'form-2-discount_percent': '15',
                'form-2-minimum_fare': '0',
                'form-2-is_active': 'on',
            },
            follow=True,
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, '3 promo code(s) created.')
        batman_promos = list(PromoCode.objects.filter(movie=batman).order_by('code'))
        interstellar_promo = PromoCode.objects.get(movie=interstellar)
        self.assertEqual([promo.code for promo in batman_promos], ['BATMAN20', 'BATMAN50'])
        self.assertEqual(
            set(batman_promos[0].screenings.values_list('pk', flat=True)),
            {batman_first.pk, batman_second.pk},
        )
        self.assertEqual(batman_promos[1].minimum_fare, Decimal('1500.00'))
        self.assertEqual(interstellar_promo.code, 'SPACE15')

    def test_anonymous_users_are_redirected_to_register_from_protected_pages(self):
        movie_url = reverse('movie_detail', args=['the-batman'])
        response = self.client.get(movie_url)

        self.assertRedirects(
            response,
            f'{reverse("register")}?{urlencode({"next": movie_url})}',
        )
        self.assertEqual(
            self.client.get(reverse('about')).status_code,
            302,
        )
        self.assertEqual(
            self.client.get(reverse('book_ticket', args=['the-batman'])).status_code,
            302,
        )
        self.assertEqual(
            self.client.get(reverse('select_seats', args=['the-batman'])).status_code,
            302,
        )
        self.assertEqual(self.client.get(reverse('profile')).status_code, 302)
        self.assertEqual(self.client.get(reverse('booking_history')).status_code, 302)

    def test_showtime_selection_opens_seat_map_and_books_selected_seats(self):
        self.log_in_test_user()
        screening = self.create_screening()
        show_date = screening.show_date
        screening_url = f'{reverse("select_seats", args=["the-batman"])}?{urlencode({
            "screening": screening.pk,
        })}'
        response = self.client.post(
            reverse('book_ticket', args=['the-batman']),
            {'screening': screening.pk},
        )

        self.assertRedirects(response, screening_url)
        seat_page = self.client.get(screening_url)
        self.assertContains(seat_page, 'SELECT YOUR SEATS')
        self.assertContains(seat_page, 'A1')
        self.assertContains(seat_page, '₹180')
        self.assertContains(seat_page, '₹250')
        self.assertContains(seat_page, 'Book seats')
        response = self.client.post(
            reverse('select_seats', args=['the-batman']),
            {
                'screening': screening.pk,
                'seats': ['A1', 'C2'],
            },
        )

        booking = Booking.objects.get()
        self.assertEqual(booking.movie_title, 'The Batman')
        self.assertEqual(booking.user.username, 'existinguser')
        self.assertEqual(booking.screening, screening)
        self.assertEqual(set(booking.seats.values_list('seat_number', flat=True)), {'A1', 'C2'})
        self.assertEqual(
            set(booking.seats.values_list('fare', flat=True)),
            {Decimal('180.00'), Decimal('250.00')},
        )
        summary_url = reverse('ticket_summary', args=[booking.pk])
        self.assertRedirects(response, summary_url)
        summary_response = self.client.get(summary_url)
        self.assertContains(summary_response, 'TICKET SUMMARY')
        self.assertContains(summary_response, 'Existing User')
        self.assertContains(summary_response, 'The Batman')
        self.assertContains(summary_response, 'CineSpot Central')
        self.assertContains(summary_response, 'Downtown')
        self.assertContains(summary_response, 'A1')
        self.assertContains(summary_response, 'C2')
        self.assertContains(summary_response, '5:00 PM')
        self.assertContains(summary_response, show_date.strftime('%A'))
        self.assertContains(summary_response, '₹430.00')
        self.assertContains(
            summary_response,
            f'href="{reverse("pay_booking", args=[booking.pk])}"',
        )
        payment_response = self.client.get(reverse('pay_booking', args=[booking.pk]))
        self.assertContains(payment_response, 'Done!')
        self.assertContains(payment_response, 'Your booking is confirmed.')
        self.assertNotContains(payment_response, 'payment gateway')
        self.assertNotContains(payment_response, 'Amount due')
        self.assertEqual(BookingPayment.objects.count(), 1)
        payment = BookingPayment.objects.get()
        self.assertEqual(payment.booking, booking)
        self.assertEqual(payment.customer_name, 'Existing User')
        self.assertEqual(payment.amount, Decimal('430.00'))
        self.client.get(reverse('pay_booking', args=[booking.pk]))
        self.assertEqual(BookingPayment.objects.count(), 1)
        self.assertContains(
            payment_response,
            f'href="{reverse("home")}"',
        )

    def test_transaction_history_is_admin_only_and_shows_recorded_revenue(self):
        self.log_in_test_user()
        user = get_user_model().objects.get(username='existinguser')
        booking = Booking.objects.create(
            movie_slug='the-batman',
            movie_title='The Batman',
            user=user,
            show_date=timezone.localdate(),
            show_time='17:00',
        )
        BookingSeat.objects.create(
            booking=booking,
            movie_slug='the-batman',
            show_date=booking.show_date,
            show_time=booking.show_time,
            seat_number='A1',
            fare=Decimal('180.00'),
        )
        self.client.get(reverse('pay_booking', args=[booking.pk]))

        response = self.client.get(reverse('admin_transactions'))

        self.assertEqual(response.status_code, 302)

        admin_user = get_user_model().objects.create_superuser(
            username='transactions-admin',
            password='SafePass123!x',
        )
        self.client.force_login(admin_user)
        response = self.client.get(reverse('admin_transactions'))
        self.assertContains(response, 'Transaction history')
        self.assertContains(response, 'Existing User')
        self.assertContains(response, '₹180.00')
        self.assertContains(
            self.client.get(reverse('admin_dashboard')),
            '₹180.00',
        )

    def test_booking_calendar_filters_screenings_by_selected_date(self):
        self.log_in_test_user()
        first_date = timezone.localdate() + timedelta(days=20)
        second_date = timezone.localdate() + timedelta(days=21)
        first_screening = self.create_screening(show_date=first_date)
        second_screening = self.create_screening(show_date=second_date)
        booking_url = reverse('book_ticket', args=['the-batman'])

        response = self.client.get(booking_url, {'date': first_date.isoformat()})

        self.assertContains(response, 'Select a date')
        self.assertContains(response, '<table class="booking-calendar">')
        self.assertContains(response, first_date.strftime('%B %Y'))
        self.assertContains(response, f'href="?date={first_date.isoformat()}"')
        self.assertContains(response, 'calendar-day-selected')
        self.assertContains(response, 'class="showtime-select"')
        self.assertContains(response, f'value="{first_screening.pk}"')
        self.assertNotContains(response, f'value="{second_screening.pk}"')

        mismatched_show = self.client.post(
            f'{booking_url}?date={first_date.isoformat()}',
            {'screening': second_screening.pk},
        )
        self.assertContains(mismatched_show, 'That showtime is no longer available.')
        self.assertFalse(Booking.objects.exists())

        valid_show = self.client.post(
            f'{booking_url}?date={first_date.isoformat()}',
            {'screening': first_screening.pk},
        )
        self.assertRedirects(
            valid_show,
            f'{reverse("select_seats", args=["the-batman"])}?screening={first_screening.pk}',
        )

        response = self.client.get(booking_url, {'date': second_date.isoformat()})

        self.assertContains(response, f'value="{second_screening.pk}"')
        self.assertNotContains(response, f'value="{first_screening.pk}"')

    def test_booked_seat_is_shown_unavailable_and_cannot_be_selected(self):
        self.log_in_test_user()
        screening = self.create_screening()
        show_date = screening.show_date
        booking = Booking.objects.create(
            movie_slug='the-batman',
            movie_title='The Batman',
            user=get_user_model().objects.get(username='existinguser'),
            show_date=show_date,
            show_time='17:00',
            screening=screening,
        )
        BookingSeat.objects.create(
            booking=booking,
            screening=screening,
            movie_slug='the-batman',
            show_date=show_date,
            show_time='17:00',
            seat_number='A1',
            fare=Decimal('180.00'),
        )
        seat_url = f'{reverse("select_seats", args=["the-batman"])}?{urlencode({
            "screening": screening.pk,
        })}'
        response = self.client.get(seat_url)

        self.assertContains(response, 'aria-label="A1 booked"')
        self.assertNotContains(response, 'value="A1"')
        response = self.client.post(
            reverse('select_seats', args=['the-batman']),
            {
                'screening': screening.pk,
                'seats': ['A1'],
            },
        )
        self.assertContains(response, 'no longer available')
        self.assertEqual(Booking.objects.count(), 1)

    def test_seat_selection_requires_at_least_one_seat(self):
        self.log_in_test_user()
        screening = self.create_screening()
        response = self.client.post(
            reverse('select_seats', args=['the-batman']),
            {
                'screening': screening.pk,
            },
        )

        self.assertContains(response, 'Select at least one available seat.')
        self.assertFalse(Booking.objects.exists())

    def test_booking_rejects_unscheduled_showtimes(self):
        self.log_in_test_user()
        self.create_screening()
        response = self.client.post(
            reverse('book_ticket', args=['the-batman']),
            {
                'screening': '99999',
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'That showtime is no longer available.')
        self.assertFalse(Booking.objects.exists())

    def test_registration_saves_profile_then_login_returns_to_requested_movie(self):
        movie_url = reverse('movie_detail', args=['the-batman'])
        register_url = f'{reverse("register")}?{urlencode({"next": movie_url})}'
        self.assertRedirects(self.client.get(movie_url), register_url)

        response = self.client.post(
            register_url,
            {
                'next': movie_url,
                'username': 'moviefan',
                'full_name': 'Movie Fan',
                'email': 'fan@example.com',
                'mobile_number': '+1 555 123 4567',
                'locality': 'Central District',
                'city': 'Springfield',
                'pincode': '12345',
                'password1': 'SafePass123!x',
                'password2': 'SafePass123!x',
            },
        )

        login_url = f'{reverse("login")}?{urlencode({"next": movie_url})}'
        self.assertRedirects(response, login_url)
        user = get_user_model().objects.get(username='moviefan')
        profile = RegistrationProfile.objects.get(user=user)
        self.assertEqual(profile.full_name, 'Movie Fan')
        self.assertEqual(profile.email, 'fan@example.com')
        self.assertFalse(self.client.get(reverse('home')).wsgi_request.user.is_authenticated)

        response = self.client.post(
            reverse('login'),
            {'username': 'moviefan', 'password': 'SafePass123!x', 'next': movie_url},
        )
        self.assertRedirects(response, movie_url)
        self.assertContains(self.client.get(movie_url), 'The Batman')
