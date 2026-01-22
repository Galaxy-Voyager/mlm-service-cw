from django.urls import path

from . import views

app_name = "mailings"

urlpatterns = [
    # Главная страница
    path("", views.HomeView.as_view(), name="home"),
    # Клиенты
    path("clients/", views.ClientListView.as_view(), name="client_list"),
    path("clients/create/", views.ClientCreateView.as_view(), name="client_create"),
    path(
        "clients/<int:pk>/update/",
        views.ClientUpdateView.as_view(),
        name="client_update",
    ),
    path(
        "clients/<int:pk>/delete/",
        views.ClientDeleteView.as_view(),
        name="client_delete",
    ),
    # Сообщения
    path("messages/", views.MessageListView.as_view(), name="message_list"),
    path("messages/create/", views.MessageCreateView.as_view(), name="message_create"),
    path(
        "messages/<int:pk>/update/",
        views.MessageUpdateView.as_view(),
        name="message_update",
    ),
    path(
        "messages/<int:pk>/delete/",
        views.MessageDeleteView.as_view(),
        name="message_delete",
    ),
    # Рассылки
    path("mailings/", views.MailingListView.as_view(), name="mailing_list"),
    path(
        "mailings/<int:pk>/", views.MailingDetailView.as_view(), name="mailing_detail"
    ),
    path("mailings/create/", views.MailingCreateView.as_view(), name="mailing_create"),
    path(
        "mailings/<int:pk>/update/",
        views.MailingUpdateView.as_view(),
        name="mailing_update",
    ),
    path(
        "mailings/<int:pk>/delete/",
        views.MailingDeleteView.as_view(),
        name="mailing_delete",
    ),
    # Попытки рассылок
    path("attempts/", views.MailingAttemptListView.as_view(), name="attempt_list"),
    # Отправка рассылок
    path("mailings/<int:pk>/send/", views.send_mailing_now, name="mailing_send"),
    path("send-test-email/", views.send_test_email_view, name="send_test_email"),
    # Для менеджеров
    path("manager/", views.ManagerDashboardView.as_view(), name="manager_dashboard"),
    path("manager/users/", views.AllUsersListView.as_view(), name="all_users"),
    path(
        "manager/users/<int:pk>/block/",
        views.UserBlockToggleView.as_view(),
        name="user_block_toggle",
    ),
    path("manager/mailings/", views.AllMailingsListView.as_view(), name="all_mailings"),
    path(
        "manager/mailings/<int:pk>/disable/",
        views.MailingDisableView.as_view(),
        name="mailing_disable",
    ),
    # Управление кешем
    path("cache-monitor/", views.CacheMonitorView.as_view(), name="cache_monitor"),
    path("clear-cache/", views.ClearCacheView.as_view(), name="clear_cache"),
    path("warmup-cache/", views.WarmupCacheView.as_view(), name="warmup_cache"),
    path("test-cache/", views.TestCacheView.as_view(), name="test_cache"),
    path("demo-info/", views.DemoInfoView.as_view(), name="demo_info"),
]
