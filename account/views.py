from django.shortcuts import render, redirect, get_object_or_404
from django.urls import reverse
from .forms import CustomUserCreationForm, CustomAuthenticationForm, MemberSignupForm
from django.contrib.auth import get_user_model, login as auth_login, logout
from django.contrib import messages
from membership.models import Subscription, MemberProfile
from django.core.mail import send_mail
from django.conf import settings
from django.template.loader import render_to_string
from django.utils.html import strip_tags


# All Auth Views Here
#
# Login, registration and password reset are React pages (frontend/src/pages/Auth).
# The forms post back here as ordinary form data; Django validates exactly as
# before and the errors go back to the page as props.

from django.contrib.auth import views as auth_views
from frontend.inertia import form_errors, location, render_page, safe_next


def _after_login(user):
    """Where a member lands after signing in or joining."""
    subscription = Subscription.objects.filter(user=user).last()
    if subscription and subscription.payment_status == 'paid':
        return reverse('dash')
    if subscription:
        return reverse('subscription_pending')
    return reverse('subscribe')


def login(request):
    if request.user.is_authenticated and request.method != 'POST':
        return location(request, safe_next(request, reverse('dash')))
    if request.method == 'POST':
        form = CustomAuthenticationForm(request, data=request.POST)
        if form.is_valid():
            user = form.get_user()
            auth_login(request, user)
            return location(request, safe_next(request, _after_login(user)))
    else:
        form = CustomAuthenticationForm()
    return render_page(request, 'Auth/Login', {
        'errors': form_errors(form),
        'email': request.POST.get('username', ''),
        'next': safe_next(request, ''),
    }, title='Sign in')


def register(request):
    if request.method == 'POST':
        form = CustomUserCreationForm(request.POST)
        if form.is_valid():
            user = form.save()

            # The profile is created by a signal; it holds the phone and state.
            profile = MemberProfile.objects.get(user=user)
            profile.phone_number = form.cleaned_data.get('phone_number')
            profile.state = form.cleaned_data.get('state')
            profile.save()

            auth_login(request, user)

            html_message = render_to_string('emails/welcome_email.html', {
                'email': user.email,
                'password': form.cleaned_data['password1'],
            })
            try:
                send_mail('Welcome to ELTAN', strip_tags(html_message), settings.DEFAULT_FROM_EMAIL,
                          [user.email], html_message=html_message, fail_silently=False)
                messages.success(request, "Welcome to ELTAN! Your account is ready.")
            except Exception as e:
                messages.warning(request, "Your account is ready, but we couldn't send the welcome email.")
                print(f"Error sending email: {str(e)}")
            return location(request, reverse('subscribe'))
    else:
        form = CustomUserCreationForm()

    def choices(field):
        return [{'value': value, 'label': label} for value, label in form.fields[field].choices
                if value and str(value).lower() != 'select']

    return render_page(request, 'Auth/Register', {
        'errors': form_errors(form),
        'values': {key: request.POST.get(key, '') for key in
                   ('email', 'first_name', 'last_name', 'gender', 'phone_number', 'state')},
        'genders': choices('gender'),
        'states': choices('state'),
        'passwordHelp': [str(text) for text in _password_help()],
    }, title='Join ELTAN')


def _password_help():
    from django.contrib.auth.password_validation import password_validators_help_texts
    return password_validators_help_texts()


class _ReactAuthPage:
    """Render one of Django's password views as a React page."""

    component = ''
    title = ''

    def render_to_response(self, context, **response_kwargs):
        form = context.get('form')
        props = {'errors': form_errors(form) if form is not None else {}}
        props.update(self.page_props(context))
        return render_page(self.request, self.component, props, title=self.title)

    def page_props(self, context):
        return {}


class PasswordResetView(_ReactAuthPage, auth_views.PasswordResetView):
    component, title = 'Auth/PasswordReset', 'Reset your password'

    def page_props(self, context):
        return {'step': 'request', 'email': self.request.POST.get('email', '')}


class PasswordResetDoneView(_ReactAuthPage, auth_views.PasswordResetDoneView):
    component, title = 'Auth/PasswordReset', 'Check your email'

    def page_props(self, context):
        return {'step': 'sent'}


class PasswordResetConfirmView(_ReactAuthPage, auth_views.PasswordResetConfirmView):
    component, title = 'Auth/PasswordReset', 'Choose a new password'

    def page_props(self, context):
        return {'step': 'choose' if context.get('validlink') else 'invalid',
                'passwordHelp': [str(text) for text in _password_help()]}


class PasswordResetCompleteView(_ReactAuthPage, auth_views.PasswordResetCompleteView):
    component, title = 'Auth/PasswordReset', 'Password changed'

    def page_props(self, context):
        return {'step': 'done'}



from django.shortcuts import render, redirect
from .forms import CustomUserCreationForm, CustomAuthenticationForm, MemberSignupForm
from django.contrib.auth import login as auth_login, logout
from django.contrib import messages
from membership.models import Subscription, MemberProfile
from .models import CustomUser
from django.db.models import Q
from django.core.mail import send_mail
from django.conf import settings
from django.template.loader import render_to_string
from django.utils.html import strip_tags

def logout_view(request):
    # Close the audit record first: logging out of a borrowed session must not
    # leave an impersonation that looks like it is still running.
    if request.session.get(impersonation.SESSION_KEY):
        impersonation.stop(request, reason='logout')
    logout(request)
    return redirect('login')


def member_search(request):
    """Public: is this person an ELTAN member?

    Answers by ELTAN number, a full email address, or a name, and shows only the
    name, the ELTAN number and whether the membership is current. Email addresses
    are never shown, so the page cannot be used to collect them.
    """
    from frontend.inertia import render_page

    query = (request.GET.get('query') or '').strip()
    from membership.access import has_member_access, is_current_member

    results, too_short, name_search_locked = [], False, False
    if query:
        users = CustomUser.objects.filter(is_active=True)
        digits = query.lstrip('#0') if query.lstrip('#').isdigit() else ''
        if '@' in query:
            users = users.filter(email__iexact=query)
        elif digits:
            users = users.filter(eltan_number=digits)
        elif len(query) < 3:
            users, too_short = users.none(), True
        elif not has_member_access(request.user):
            # Anyone may check one person by ELTAN number or email; browsing by name is for members.
            users, name_search_locked = users.none(), True
        else:
            words = query.split()
            condition = Q()
            for word in words:
                condition &= Q(first_name__icontains=word) | Q(last_name__icontains=word)
            users = users.filter(condition)
        results = [{
            'name': f'{u.first_name} {u.last_name}'.strip() or 'ELTAN member',
            'eltanNumber': u.eltan_number or '',
            'active': is_current_member(u),
        } for u in users.order_by('last_name', 'first_name')[:20]]
    return render_page(request, 'Member/Search', {
        'query': query, 'results': results, 'tooShort': too_short, 'nameSearchLocked': name_search_locked,
        'joinUrl': reverse('register'), 'subscribeUrl': reverse('subscribe'),
    }, title='Verify a member', noindex=bool(query))





# ---------------------------------------------------------------------------
# Admin impersonation
#
# Staff can borrow a member's session to see what the member sees. The rules
# that make that safe live in account/impersonation.py; these views are the
# doors into it. Both require POST, so no impersonation can ever start or stop
# from a link someone was tricked into following.
# ---------------------------------------------------------------------------

from django.contrib.admin.views.decorators import staff_member_required
from django.views.decorators.http import require_POST
from . import impersonation


@staff_member_required
def impersonate_user(request, user_id):
    """Confirm, then sign the current session in as ``user_id``.

    GET shows what is about to happen and who will be able to see it afterwards;
    POST performs the switch. Deliberately two steps: taking over someone's
    account is not something to do by misclicking a row in a list.
    """
    User = get_user_model()
    target = get_object_or_404(User, pk=user_id)

    try:
        impersonation.check_permission(request.user, target)
    except impersonation.ImpersonationDenied as denied:
        messages.error(request, str(denied))
        return redirect('admin:account_customuser_changelist')

    if request.method != 'POST':
        from frontend.inertia import render_page
        # Submitted as a native form (a full page load) so the banner the
        # middleware paints into HTML pages is on screen from the first page.
        return render_page(request, 'Staff/Impersonate', {
            'target': {
                'name': f'{target.first_name} {target.last_name}'.strip(), 'email': target.email,
                'eltanNumber': target.eltan_number or '', 'joined': target.date_joined, 'lastLogin': target.last_login,
            },
            'action': reverse('impersonate_user', args=[target.pk]),
            'cancelUrl': reverse('admin:account_customuser_change', args=[target.pk]),
        }, title=f'Sign in as {target.email}', noindex=True)

    try:
        impersonation.start(request, target)
    except impersonation.ImpersonationDenied as denied:
        messages.error(request, str(denied))
        return redirect('admin:account_customuser_changelist')

    messages.info(
        request,
        f"You are now viewing the site as {target.email}. "
        "Use the red banner at the bottom of the page to stop.",
    )
    return redirect('dash')


@require_POST
def stop_impersonation(request):
    """Hand the session back to the administrator who borrowed it.

    Not staff-gated on purpose: the person holding the session right now is the
    *member*, not a staff account, so a staff check here would lock the only
    people who can press this button out of pressing it. The session itself is
    the credential — it only works if this session was impersonating.
    """
    if not request.session.get(impersonation.SESSION_KEY):
        return redirect('home')

    impersonator = impersonation.stop(request, reason='manual')
    if impersonator is None:
        messages.info(request, "That session has ended. Please sign in again.")
        return redirect('login')

    messages.success(request, f"You are signed in as {impersonator.email} again.")
    return redirect('admin:account_customuser_changelist')
