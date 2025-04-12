from django.urls import path

from . import views

urlpatterns = [
    path("listings/", views.ListingList.as_view()),
    path("listings/<int:pk>/", views.ListingDetail.as_view()),
    path("listings/<int:pk>/withdraw/", views.ListingWithdraw.as_view()),
    path("listings/<int:pk>/reserve/", views.ListingReserve.as_view()),
    path("reservations/", views.ReservationList.as_view()),
    path("reservations/<int:pk>/cancel/", views.ReservationCancel.as_view()),
    path("reservations/<int:pk>/complete/", views.ReservationComplete.as_view()),
    path("wanted/", views.WantedList.as_view()),
    path("wanted/<int:pk>/", views.WantedDetail.as_view()),
]
