from django.shortcuts import get_object_or_404, render, redirect
from django.http import HttpResponseRedirect
from .models import Course, Enrollment, Question, Choice, Submission
from django.contrib.auth.models import User
from django.urls import reverse
from django.views import generic
from django.contrib.auth import login, logout, authenticate
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_POST
from django.db import transaction
import logging

logger = logging.getLogger(__name__)


# User registration
def registration_request(request):
    context = {}

    if request.method == 'GET':
        return render(
            request,
            'onlinecourse/user_registration_bootstrap.html',
            context
        )

    elif request.method == 'POST':
        username = request.POST['username']
        password = request.POST['psw']
        first_name = request.POST['firstname']
        last_name = request.POST['lastname']

        user_exist = False

        try:
            User.objects.get(username=username)
            user_exist = True
        except User.DoesNotExist:
            logger.error("New user")

        if not user_exist:
            user = User.objects.create_user(
                username=username,
                first_name=first_name,
                last_name=last_name,
                password=password
            )

            login(request, user)
            return redirect("onlinecourse:index")

        else:
            context['message'] = "User already exists."

            return render(
                request,
                'onlinecourse/user_registration_bootstrap.html',
                context
            )


# User login
def login_request(request):
    context = {}

    if request.method == "POST":
        username = request.POST['username']
        password = request.POST['psw']

        user = authenticate(
            username=username,
            password=password
        )

        if user is not None:
            login(request, user)
            return redirect('onlinecourse:index')

        else:
            context['message'] = "Invalid username or password."

            return render(
                request,
                'onlinecourse/user_login_bootstrap.html',
                context
            )

    else:
        return render(
            request,
            'onlinecourse/user_login_bootstrap.html',
            context
        )


# User logout
def logout_request(request):
    logout(request)
    return redirect('onlinecourse:index')


# Check course enrollment
def check_if_enrolled(user, course):
    is_enrolled = False

    if user.id is not None:
        num_results = Enrollment.objects.filter(
            user=user,
            course=course
        ).count()

        if num_results > 0:
            is_enrolled = True

    return is_enrolled


# Course list
class CourseListView(generic.ListView):
    template_name = 'onlinecourse/course_list_bootstrap.html'
    context_object_name = 'course_list'

    def get_queryset(self):
        user = self.request.user

        courses = Course.objects.order_by(
            '-total_enrollment'
        )[:10]

        for course in courses:
            if user.is_authenticated:
                course.is_enrolled = check_if_enrolled(
                    user,
                    course
                )

        return courses


# Course details
class CourseDetailView(generic.DetailView):
    model = Course
    template_name = 'onlinecourse/course_detail_bootstrap.html'


# Course enrollment
def enroll(request, course_id):
    course = get_object_or_404(Course, pk=course_id)
    user = request.user

    is_enrolled = check_if_enrolled(user, course)

    if not is_enrolled and user.is_authenticated:
        Enrollment.objects.create(
            user=user,
            course=course,
            mode='honor'
        )

        course.total_enrollment += 1
        course.save()

    return HttpResponseRedirect(
        reverse(
            viewname='onlinecourse:course_details',
            args=(course.id,)
        )
    )


# Extract selected answers from the exam form
def extract_answers(request):
    submitted_answers = []

    for key in request.POST:
        if key.startswith('choice'):
            try:
                choice_id = int(request.POST[key])
                submitted_answers.append(choice_id)
            except (ValueError, TypeError):
                continue

    return submitted_answers


# Submit exam
@login_required(login_url='onlinecourse:login')
@require_POST
@transaction.atomic
def submit(request, course_id):

    # Get the course and current user
    course = get_object_or_404(Course, pk=course_id)
    user = request.user

    # Get the associated enrollment
    enrollment = get_object_or_404(
        Enrollment,
        user=user,
        course=course
    )

    # Create a submission record
    submission = Submission.objects.create(
        enrollment=enrollment
    )

    # Extract selected choice IDs
    selected_ids = extract_answers(request)

    # Only accept choices belonging to this course
    selected_choices = Choice.objects.filter(
        id__in=selected_ids,
        question__course=course
    )

    # Store selected choices
    submission.choices.set(selected_choices)

    # Redirect to exam results
    return redirect(
        'onlinecourse:show_exam_result',
        course_id=course.id,
        submission_id=submission.id
    )


# Evaluate and display exam results
@login_required(login_url='onlinecourse:login')
def show_exam_result(request, course_id, submission_id):

    # Get course
    course = get_object_or_404(
        Course,
        pk=course_id
    )

    # Get submission belonging to the current user
    submission = get_object_or_404(
        Submission,
        pk=submission_id,
        enrollment__course=course,
        enrollment__user=request.user
    )

    # Get selected choice IDs
    selected_ids = list(
        submission.choices.values_list(
            'id',
            flat=True
        )
    )

    total_score = 0
    earned_score = 0
    question_results = []

    questions = Question.objects.filter(
        course=course
    )

    # Evaluate each question
    for question in questions:

        total_score += question.grade

        choices = list(question.choice_set.all())

        correct_ids = {
            choice.id
            for choice in choices
            if choice.is_correct
        }

        selected_question_ids = {
            choice.id
            for choice in choices
            if choice.id in selected_ids
        }

        # All correct choices must be selected,
        # and no incorrect choices should be selected.
        is_correct = (
            bool(correct_ids)
            and question.is_get_score(selected_ids)
            and selected_question_ids == correct_ids
        )

        if is_correct:
            earned_score += question.grade

        question_results.append({
            'question': question,
            'choices': choices,
            'is_correct': is_correct,
            'earned_grade': question.grade if is_correct else 0
        })

    # Calculate percentage grade
    if total_score > 0:
        grade = round(
            (earned_score / total_score) * 100,
            2
        )
    else:
        grade = 0

    context = {
        'course': course,
        'submission': submission,
        'selected_ids': selected_ids,
        'grade': grade,
        'earned_score': earned_score,
        'total_score': total_score,
        'question_results': question_results
    }

    return render(
        request,
        'onlinecourse/exam_result_bootstrap.html',
        context
    )