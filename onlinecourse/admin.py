from django.contrib import admin

from .models import (
    Course,
    Lesson,
    Instructor,
    Learner,
    Question,
    Choice,
    Submission,
)


# Inline for adding choices directly inside a question
class ChoiceInline(admin.StackedInline):
    model = Choice
    extra = 4


# Inline for adding questions directly inside a course
class QuestionInline(admin.StackedInline):
    model = Question
    extra = 2


# Inline for adding lessons directly inside a course
class LessonInline(admin.StackedInline):
    model = Lesson
    extra = 5


# Course admin configuration
class CourseAdmin(admin.ModelAdmin):
    inlines = [LessonInline, QuestionInline]
    list_display = ('name', 'pub_date')
    list_filter = ['pub_date']
    search_fields = ['name', 'description']


# Lesson admin configuration
class LessonAdmin(admin.ModelAdmin):
    list_display = ['title']


# Question admin configuration
class QuestionAdmin(admin.ModelAdmin):
    inlines = [ChoiceInline]
    list_display = ['content', 'grade']


# Register all models
admin.site.register(Course, CourseAdmin)
admin.site.register(Lesson, LessonAdmin)
admin.site.register(Instructor)
admin.site.register(Learner)

admin.site.register(Question, QuestionAdmin)
admin.site.register(Choice)
admin.site.register(Submission)