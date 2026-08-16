import random
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from django.utils import timezone
from .models import Interview, InterviewResponse, InterviewQuestionBank
from .serializers import InterviewSerializer, InterviewQuestionBankSerializer
from .ai_feedback import generate_ai_feedback

DEFAULT_QUESTIONS = {
    'technical': [
        "Explain the difference between SQL and NoSQL databases.",
        "What is the time complexity of binary search?",
        "Describe REST API principles.",
        "What is the difference between synchronous and asynchronous programming?",
        "How does garbage collection work in most programming languages?",
    ],
    'hr': [
        "Tell me about yourself.",
        "Why do you want to work with us?",
        "Describe a time you handled conflict at work.",
        "What are your greatest strengths and weaknesses?",
        "Where do you see yourself in 5 years?",
    ],
    'behavioral': [
        "Describe a challenging project and how you overcame obstacles.",
        "Tell me about a time you failed and what you learned.",
        "How do you handle tight deadlines?",
        "Describe a time you worked in a team to achieve a goal.",
    ],
    'coding': [
        "Explain how you would reverse a linked list.",
        "How would you find duplicate elements in an array efficiently?",
        "Explain the concept of recursion with an example.",
        "How do you optimize a slow database query?",
    ],
}


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def start_interview(request):
    interview_type = request.data.get('interview_type', 'technical')
    interview = Interview.objects.create(user=request.user, interview_type=interview_type)

    bank_questions = list(InterviewQuestionBank.objects.filter(interview_type=interview_type).values_list('text', flat=True))
    questions = bank_questions if bank_questions else DEFAULT_QUESTIONS.get(interview_type, DEFAULT_QUESTIONS['technical'])
    questions = list(questions)
    random.shuffle(questions)
    questions = questions[:5]

    for i, q in enumerate(questions):
        InterviewResponse.objects.create(interview=interview, question_text=q, order=i)

    return Response(InterviewSerializer(interview).data, status=201)


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def submit_response(request, interview_id):
    try:
        interview = Interview.objects.get(id=interview_id, user=request.user)
    except Interview.DoesNotExist:
        return Response({'detail': 'Not found.'}, status=404)

    response_id = request.data.get('response_id')
    answer_text = request.data.get('answer_text', '')
    duration = request.data.get('duration_seconds', 0)
    try:
        resp = interview.responses.get(id=response_id)
    except InterviewResponse.DoesNotExist:
        return Response({'detail': 'Response not found.'}, status=404)

    resp.answer_text = answer_text
    resp.answer_duration_seconds = duration
    resp.save()
    return Response(InterviewSerializer(interview).data)


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def complete_interview(request, interview_id):
    try:
        interview = Interview.objects.get(id=interview_id, user=request.user)
    except Interview.DoesNotExist:
        return Response({'detail': 'Not found.'}, status=404)

    interview.duration_seconds = request.data.get('duration_seconds', interview.duration_seconds)
    feedback = generate_ai_feedback(interview)
    for key, value in feedback.items():
        setattr(interview, key, value)
    interview.status = 'completed'
    interview.completed_at = timezone.now()
    interview.save()

    return Response(InterviewSerializer(interview).data)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def my_interviews(request):
    interviews = Interview.objects.filter(user=request.user).order_by('-started_at')
    return Response(InterviewSerializer(interviews, many=True).data)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def interview_detail(request, interview_id):
    try:
        interview = Interview.objects.get(id=interview_id, user=request.user)
    except Interview.DoesNotExist:
        return Response({'detail': 'Not found.'}, status=404)
    return Response(InterviewSerializer(interview).data)
