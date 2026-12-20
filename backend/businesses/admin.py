from django.contrib import admin

from .models import Business, Membership, Professional, Service


@admin.register(Business)
class BusinessAdmin(admin.ModelAdmin):
    list_display = ('name', 'owner', 'slug', 'is_active', 'created_at')
    search_fields = ('name', 'slug')
    prepopulated_fields = {'slug': ('name',)}
    list_filter = ('is_active',)

    def get_readonly_fields(self, request, obj=None):
        # Panel access comes from Membership: changing the owner here would leave the old one in
        return ('owner',) if obj else ()

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        if not change:
            Membership.objects.get_or_create(
                user=obj.owner, defaults={'business': obj, 'role': Membership.OWNER}
            )


@admin.register(Membership)
class MembershipAdmin(admin.ModelAdmin):
    list_display = ('user', 'business', 'role', 'created_at')
    search_fields = ('user__email', 'business__name')
    list_filter = ('role',)


@admin.register(Service)
class ServiceAdmin(admin.ModelAdmin):
    list_display = ('name', 'business', 'duration_minutes', 'price', 'is_active')
    search_fields = ('name', 'business__name')
    list_filter = ('is_active', 'category')


@admin.register(Professional)
class ProfessionalAdmin(admin.ModelAdmin):
    list_display = ('user', 'business', 'is_active', 'created_at')
    search_fields = ('user__email', 'business__name')
    list_filter = ('is_active',)
    filter_horizontal = ('services',)
