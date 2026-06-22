"""Демо-данные для HomeService.

Использование:
    python manage.py seed_demo_data
    python manage.py seed_demo_data --reset    # очистить и пересоздать
"""
from datetime import timedelta
from decimal import Decimal

from django.contrib.gis.geos import Point
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from apps.categories.models import ServiceCategory
from apps.chat.models import ChatRoom, Message
from apps.disputes.models import Dispute, DisputeJudge, DisputeStatus
from apps.notifications.models import Notification
from apps.orders.models import Order, OrderStatus
from apps.payments.models import Payment, PaymentStatus, Payout, PayoutStatus
from apps.profiles.models import MasterProfile, Profile
from apps.reviews.models import Review
from apps.support.models import (
    EmergencyIncident, EmergencyStatus, EmergencyPriority,
    SupportActionLog, SupportActionType,
)
from apps.users.models import User, UserRole


CATEGORIES = [
    ('Уборка',                    'cleaning',           'sparkles'),
    ('Сантехника',                'plumbing',           'droplet'),
    ('Электрика',                 'electrics',          'zap'),
    ('Ремонт',                    'repair',             'wrench'),
    ('Сборка мебели',             'furniture-assembly', 'package'),
    ('Ремонт мебели',             'furniture-repair',   'hammer'),
    ('Грузоперевозки',            'moving',             'truck'),
    ('Помощь по дому',            'home-help',          'home'),
    ('Ремонт бытовой техники',    'appliance-service',  'cpu'),
    ('Мелкий бытовой ремонт',     'small-repairs',      'tool'),
]


class Command(BaseCommand):
    help = 'Создаёт демо-данные: категории, пользователей, заказы, оплаты, споры, обращения.'

    def add_arguments(self, parser):
        parser.add_argument('--reset', action='store_true', help='Очистить демо-данные перед посевом.')

    @transaction.atomic
    def handle(self, *args, **options):
        if options.get('reset'):
            self.stdout.write(self.style.WARNING('Очищаем демо-данные...'))
            SupportActionLog.objects.all().delete()
            EmergencyIncident.objects.all().delete()
            DisputeJudge.objects.all().delete()
            Dispute.objects.all().delete()
            Review.objects.all().delete()
            Message.objects.all().delete()
            ChatRoom.objects.all().delete()
            Payout.objects.all().delete()
            Payment.objects.all().delete()
            Notification.objects.all().delete()
            Order.objects.all().delete()
            MasterProfile.objects.all().delete()
            Profile.objects.all().delete()
            User.objects.exclude(is_superuser=True).delete()
            ServiceCategory.objects.all().delete()

        self.stdout.write('Создаём категории...')
        cats = {}
        for name, slug, icon in CATEGORIES:
            cat, _ = ServiceCategory.objects.get_or_create(
                slug=slug,
                defaults={'name': name, 'icon': icon, 'description': f'Услуги: {name.lower()}'},
            )
            if cat.name != name:
                cat.name = name
                cat.save(update_fields=['name'])
            cats[slug] = cat

        self.stdout.write('Создаём пользователей...')
        customer = self._ensure_user('+70000000001', UserRole.CUSTOMER, 'Анна',  'Иванова')
        customer2 = self._ensure_user('+70000000004', UserRole.CUSTOMER, 'Дмитрий', 'Соколов')
        master  = self._ensure_user('+70000000002', UserRole.MASTER,   'Борис', 'Петров')
        support = self._ensure_user('+70000000003', UserRole.SUPPORT,  'Светлана', 'Кузнецова')

        # Дополнительные мастера: судьи + ещё один исполнитель
        judge1 = self._ensure_user('+70000000010', UserRole.MASTER, 'Алексей',  'Смирнов')
        judge2 = self._ensure_user('+70000000011', UserRole.MASTER, 'Михаил',   'Орлов')
        judge3 = self._ensure_user('+70000000012', UserRole.MASTER, 'Сергей',   'Волков')
        master2 = self._ensure_user('+70000000020', UserRole.MASTER, 'Игорь',    'Морозов')

        # Москва: центр около (37.6173, 55.7558)
        moscow_center = Point(37.6173, 55.7558, srid=4326)
        tverskaya     = Point(37.6055, 55.7626, srid=4326)
        arbat         = Point(37.5917, 55.7494, srid=4326)
        pokrovka      = Point(37.6471, 55.7595, srid=4326)
        khamovniki    = Point(37.5832, 55.7359, srid=4326)
        sadovaya      = Point(37.6262, 55.7700, srid=4326)
        bolshaya_d    = Point(37.6126, 55.7635, srid=4326)
        novokuznetsk  = Point(37.6359, 55.7411, srid=4326)
        far           = Point(50.0, 60.0, srid=4326)  # за пределами Москвы

        self._configure_master(
            master, base=moscow_center, radius_km=25,
            categories=[cats['cleaning'], cats['plumbing'], cats['repair'], cats['electrics']],
            verified=True, completed=12, bio='Мастер с опытом 8 лет. Сантехника, электрика, мелкий ремонт.',
        )
        self._configure_master(
            master2, base=moscow_center, radius_km=15,
            categories=[cats['cleaning'], cats['furniture-assembly']],
            verified=True, completed=4, bio='Сборка мебели и уборка.',
        )
        for u, cnt in ((judge1, 9), (judge2, 7), (judge3, 11)):
            self._configure_master(
                u, base=moscow_center, radius_km=20,
                categories=[cats['cleaning'], cats['repair']],
                verified=True, completed=cnt, bio='Проверенный мастер.',
            )

        self.stdout.write('Создаём заказы...')

        # 1) Опубликованный — без оплаты, ждёт мастера
        o_pub = self._make_order(
            customer=customer, category=cats['cleaning'],
            title='Уборка двухкомнатной квартиры',
            description='Стандартная уборка, около 4 часов. Окна снаружи мыть не нужно.',
            price=Decimal('3500.00'), location=tverskaya,
            address='Москва, ул. Тверская, д. 7, кв. 42',
            area='Тверской район',
            status=OrderStatus.PUBLISHED,
        )
        self._make_payment(o_pub, PaymentStatus.PENDING)

        # 2) Опубликованный №2 — другая категория, ждёт мастера
        o_pub2 = self._make_order(
            customer=customer2, category=cats['plumbing'],
            title='Подтекает кран на кухне',
            description='Капает вода из-под основания смесителя. Нужна замена прокладок или смесителя.',
            price=Decimal('1800.00'), location=novokuznetsk,
            address='Москва, ул. Большая Ордынка, д. 17, кв. 5',
            area='Замоскворечье',
            status=OrderStatus.PUBLISHED,
        )
        self._make_payment(o_pub2, PaymentStatus.PENDING)

        # 3) Назначенный — мастер принял, ждёт оплаты заказчиком
        o_assigned = self._make_order(
            customer=customer, category=cats['plumbing'],
            title='Замена сифона под раковиной',
            description='Старый сифон протекает. Запчасть купите свою или согласуем.',
            price=Decimal('2000.00'), location=arbat,
            address='Москва, ул. Арбат, д. 12, кв. 5',
            area='Район Арбат',
            status=OrderStatus.ASSIGNED, master=master,
        )
        o_assigned.assigned_at = timezone.now() - timedelta(hours=2)
        o_assigned.save()
        self._make_payment(o_assigned, PaymentStatus.PENDING)
        ChatRoom.objects.get_or_create(order=o_assigned, defaults={'customer': customer, 'master': master})

        # 3.5) Оплачен — мастер может начать работу
        o_paid = self._make_order(
            customer=customer2, category=cats['cleaning'],
            title='Мойка окон в квартире',
            description='Помыть окна в трёх комнатах изнутри.',
            price=Decimal('2500.00'), location=sadovaya,
            address='Москва, ул. Малая Бронная, д. 21, кв. 9',
            area='Пресненский район',
            status=OrderStatus.PAID, master=master2,
        )
        o_paid.assigned_at = timezone.now() - timedelta(hours=3)
        o_paid.paid_at = timezone.now() - timedelta(hours=1)
        o_paid.save()
        self._make_payment(o_paid, PaymentStatus.HELD)
        ChatRoom.objects.get_or_create(order=o_paid, defaults={'customer': customer2, 'master': master2})

        # 4) В работе
        o_in_progress = self._make_order(
            customer=customer, category=cats['repair'],
            title='Заделка дыр в стене',
            description='Две дыры в стене гостиной после переезда.',
            price=Decimal('4000.00'), location=pokrovka,
            address='Москва, ул. Покровка, д. 5, кв. 12',
            area='Басманный район',
            status=OrderStatus.IN_PROGRESS, master=master,
        )
        o_in_progress.assigned_at = timezone.now() - timedelta(hours=4)
        o_in_progress.paid_at = timezone.now() - timedelta(hours=3, minutes=30)
        o_in_progress.started_at = timezone.now() - timedelta(hours=3)
        o_in_progress.save()
        self._make_payment(o_in_progress, PaymentStatus.HELD)
        room_ip, _ = ChatRoom.objects.get_or_create(order=o_in_progress, defaults={'customer': customer, 'master': master})
        Message.objects.get_or_create(room=room_ip, sender=master, defaults={'text': 'Здравствуйте! Подъезжаю в 14:00.'})
        Message.objects.get_or_create(room=room_ip, sender=customer, defaults={'text': 'Хорошо, жду!'})

        # 5) Работа выполнена — заказчик может подтвердить (cooldown идёт)
        o_done = self._make_order(
            customer=customer, category=cats['cleaning'],
            title='Генеральная уборка перед переездом',
            description='Глубокая уборка трёхкомнатной квартиры.',
            price=Decimal('5500.00'), location=khamovniki,
            address='Москва, Комсомольский пр-т, д. 3, кв. 88',
            area='Хамовники',
            status=OrderStatus.WORK_MARKED_DONE, master=master,
        )
        now = timezone.now()
        o_done.assigned_at = now - timedelta(hours=6)
        o_done.paid_at = now - timedelta(hours=5, minutes=30)
        o_done.started_at = now - timedelta(hours=5)
        o_done.done_marked_at = now - timedelta(minutes=15)
        o_done.can_confirm_after = now + timedelta(minutes=45)
        o_done.save()
        self._make_payment(o_done, PaymentStatus.HELD)
        room_done, _ = ChatRoom.objects.get_or_create(order=o_done, defaults={'customer': customer, 'master': master})
        Message.objects.get_or_create(room=room_done, sender=master, defaults={'text': 'Работа выполнена, можете принимать.'})

        # 6) Экстренная ситуация
        o_emerg = self._make_order(
            customer=customer, category=cats['plumbing'],
            title='Прорыв трубы под мойкой',
            description='Вода льётся из-под раковины, нужен срочный ремонт.',
            price=Decimal('8000.00'), location=sadovaya,
            address='Москва, Садовая-Кудринская, д. 1, кв. 10',
            area='Тверской район',
            status=OrderStatus.EMERGENCY_FLAGGED, master=master2,
        )
        o_emerg.assigned_at = timezone.now() - timedelta(hours=2)
        o_emerg.paid_at = timezone.now() - timedelta(hours=1, minutes=30)
        o_emerg.started_at = timezone.now() - timedelta(hours=1)
        o_emerg.emergency_flagged_at = timezone.now() - timedelta(minutes=10)
        o_emerg.save()
        self._make_payment(o_emerg, PaymentStatus.HELD)
        EmergencyIncident.objects.create(
            order=o_emerg, created_by=customer, customer=customer, master=master2,
            reason='Мастер отказывается продолжать работу и требует доплату вдвое больше согласованной цены.',
            status=EmergencyStatus.OPEN, priority=EmergencyPriority.CRITICAL,
            previous_order_status=OrderStatus.IN_PROGRESS,
        )

        # Уведомление: ожидаем оплаты по o_assigned
        Notification.objects.create(
            user=customer, type='order_taken',
            title='Мастер согласился',
            body=f'Мастер принял заказ №{o_assigned.id}. Оплатите заказ, чтобы мастер мог начать работу.',
            payload={'order_id': o_assigned.id},
        )

        # 7) Открыт спор (идёт голосование)
        o_disp = self._make_order(
            customer=customer, category=cats['repair'],
            title='Покраска стен в спальне',
            description='Покраска двух стен. Краска заказчика.',
            price=Decimal('6000.00'), location=bolshaya_d,
            address='Москва, ул. Большая Дмитровка, д. 9, кв. 21',
            area='Тверской район',
            status=OrderStatus.DISPUTE_OPENED, master=master,
        )
        o_disp.assigned_at = timezone.now() - timedelta(hours=8)
        o_disp.paid_at = timezone.now() - timedelta(hours=7)
        o_disp.started_at = timezone.now() - timedelta(hours=6)
        o_disp.done_marked_at = timezone.now() - timedelta(hours=2)
        o_disp.dispute_opened_at = timezone.now() - timedelta(hours=1)
        o_disp.save()
        self._make_payment(o_disp, PaymentStatus.HELD)
        dispute = Dispute.objects.create(
            order=o_disp, opened_by=customer,
            reason='Качество покраски не соответствует заявленному',
            comment='Видны разводы и непрокрашенные участки.',
            status=DisputeStatus.VOTING,
        )
        for j in (judge1, judge2, judge3):
            DisputeJudge.objects.create(dispute=dispute, master=j)

        # 8) Завершённый заказ с отзывами (для блока «Завершённые» и для рейтинга мастера)
        o_done2 = self._make_order(
            customer=customer2, category=cats['furniture-assembly'],
            title='Сборка шкафа-купе',
            description='Шкаф из IKEA, размер 250×220.',
            price=Decimal('3200.00'), location=moscow_center,
            address='Москва, ул. Малая Бронная, д. 4, кв. 17',
            area='Пресненский район',
            status=OrderStatus.CONFIRMED, master=master2,
        )
        long_ago = timezone.now() - timedelta(days=3)
        o_done2.assigned_at  = long_ago + timedelta(hours=1)
        o_done2.paid_at      = long_ago + timedelta(hours=1, minutes=30)
        o_done2.started_at   = long_ago + timedelta(hours=2)
        o_done2.done_marked_at = long_ago + timedelta(hours=5)
        o_done2.can_confirm_after = long_ago + timedelta(hours=6)
        o_done2.completed_at = long_ago + timedelta(hours=7)
        o_done2.save()
        p = self._make_payment(o_done2, PaymentStatus.CAPTURED)
        p.captured_at = o_done2.completed_at
        p.save(update_fields=['captured_at'])
        Payout.objects.create(
            order=o_done2, master=master2, amount=o_done2.price,
            status=PayoutStatus.PAID,
            scheduled_at=o_done2.completed_at,
            paid_at=o_done2.completed_at + timedelta(minutes=2),
        )
        # Двусторонние отзывы (опубликованы)
        now2 = timezone.now()
        Review.objects.create(
            order=o_done2, author=customer2, target=master2,
            rating=5, comment='Очень аккуратно собрал, всё ровно.',
            is_published=True, published_at=now2,
        )
        Review.objects.create(
            order=o_done2, author=master2, target=customer2,
            rating=5, comment='Удобный клиент, всё подготовил заранее.',
            is_published=True, published_at=now2,
        )
        # Обновим рейтинг master2 в профиле
        master2_profile = master2.profile
        master2_profile.rating = Decimal('5.00')
        master2_profile.reviews_count = 1
        master2_profile.save(update_fields=['rating', 'reviews_count'])

        # Несколько уведомлений для заказчика
        Notification.objects.create(
            user=customer, type='order_taken',
            title='Мастер назначен',
            body=f'Ваш заказ №{o_assigned.id} принят мастером.',
            payload={'order_id': o_assigned.id},
        )
        Notification.objects.create(
            user=customer, type='work_started',
            title='Работа начата',
            body=f'Мастер приступил к работе по заказу №{o_in_progress.id}.',
            payload={'order_id': o_in_progress.id},
        )
        Notification.objects.create(
            user=customer, type='work_done',
            title='Работа выполнена мастером',
            body=f'Подтвердите выполнение заказа №{o_done.id} после периода ожидания.',
            payload={'order_id': o_done.id},
        )

        self.stdout.write(self.style.SUCCESS('Демо-данные созданы.'))
        self.stdout.write('Тестовые пользователи:')
        self.stdout.write('  Заказчик:    +70000000001 (Анна Иванова)')
        self.stdout.write('  Заказчик 2:  +70000000004 (Дмитрий Соколов)')
        self.stdout.write('  Мастер:      +70000000002 (Борис Петров)')
        self.stdout.write('  Поддержка:   +70000000003 (Светлана Кузнецова)')
        self.stdout.write('Коды OTP выводятся в лог backend (тестовый SMS-провайдер).')

    # ----- helpers -----
    def _ensure_user(self, phone, role, first_name='', last_name=''):
        user, _ = User.objects.get_or_create(
            phone=phone,
            defaults={'role': role, 'is_phone_verified': True},
        )
        if user.role != role:
            user.role = role
            user.save(update_fields=['role'])
        profile, _ = Profile.objects.get_or_create(user=user)
        if first_name or last_name:
            profile.first_name = first_name or profile.first_name
            profile.last_name = last_name or profile.last_name
            profile.save(update_fields=['first_name', 'last_name', 'updated_at'])
        return user

    def _configure_master(self, user, *, base, radius_km, categories, verified, completed, bio=''):
        mp, _ = MasterProfile.objects.get_or_create(user=user)
        mp.base_location = base
        mp.base_address = 'Москва'
        mp.work_radius_km = radius_km
        mp.is_verified = verified
        mp.completed_orders_count = completed
        mp.is_available = True
        if bio:
            mp.bio = bio
        mp.save()
        mp.categories.set(categories)
        return mp

    def _make_order(self, *, customer, category, title, description, price, location, address, area, status, master=None):
        return Order.objects.create(
            customer=customer,
            master=master,
            category=category,
            title=title,
            description=description,
            address_full=address,
            address_public_area=area,
            location=location,
            price=price,
            status=status,
        )

    def _make_payment(self, order, status):
        return Payment.objects.create(
            order=order,
            customer=order.customer,
            amount=order.price,
            status=status,
            held_at=timezone.now() if status in (PaymentStatus.HELD, PaymentStatus.CAPTURED) else None,
        )
