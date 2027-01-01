from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from .models import Choice, Course, Enrollment, Question, Submission


class ExamTests(TestCase):
    def setUp(self):
        self.course = Course.objects.create(name='Django', description='Learn Django')
        self.q1 = Question.objects.create(course=self.course, content='Pick two', grade=50)
        self.q1_a = Choice.objects.create(question=self.q1, content='a', is_correct=True)
        self.q1_b = Choice.objects.create(question=self.q1, content='b', is_correct=True)
        self.q1_wrong = Choice.objects.create(question=self.q1, content='c')
        self.q2 = Question.objects.create(course=self.course, content='Pick one', grade=50)
        self.q2_right = Choice.objects.create(question=self.q2, content='yes', is_correct=True)
        self.q2_wrong = Choice.objects.create(question=self.q2, content='no')

        self.learner = User.objects.create_user('learner', first_name='Lea')
        self.other = User.objects.create_user('other')
        Enrollment.objects.create(user=self.learner, course=self.course)
        self.client.force_login(self.learner)

    def take_exam(self, *choices):
        data = {'choice_%d' % c.id: c.id for c in choices}
        return self.client.post(
            reverse('onlinecourse:submit', args=(self.course.id,)), data, follow=True)

    def test_all_correct_passes(self):
        response = self.take_exam(self.q1_a, self.q1_b, self.q2_right)
        self.assertEqual(response.context['grade'], 100)
        self.assertContains(response, 'Congratulations, Lea!')

    def test_missed_choice_gets_no_score(self):
        response = self.take_exam(self.q1_a, self.q2_right)
        self.assertEqual(response.context['grade'], 50)
        self.assertContains(response, 'Failed.')
        self.assertContains(response, 'Not selected: b')

    def test_selecting_everything_fails(self):
        response = self.take_exam(*Choice.objects.all())
        self.assertEqual(response.context['grade'], 0)

    def test_empty_submission_fails(self):
        self.assertEqual(self.take_exam().context['grade'], 0)

    def test_choices_of_other_courses_are_ignored(self):
        course = Course.objects.create(name='Other', description='Other')
        question = Question.objects.create(course=course, content='Other')
        choice = Choice.objects.create(question=question, content='x', is_correct=True)
        self.take_exam(choice, self.q2_right)
        self.assertEqual(list(Submission.objects.get().choices.all()), [self.q2_right])

    def test_exam_needs_enrollment(self):
        url = reverse('onlinecourse:course_details', args=(self.course.id,))
        self.assertContains(self.client.get(url), 'Start Exam')
        self.client.force_login(self.other)
        self.assertNotContains(self.client.get(url), 'Start Exam')
        self.take_exam(self.q2_right)
        self.assertEqual(Submission.objects.count(), 0)

    def test_result_is_private_to_the_learner(self):
        self.take_exam(self.q2_right)
        url = reverse('onlinecourse:show_exam_result',
                      args=(self.course.id, Submission.objects.get().id))
        self.assertEqual(self.client.get(url).status_code, 200)
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(url).status_code, 404)
        self.client.logout()
        self.assertEqual(self.client.get(url).status_code, 302)
