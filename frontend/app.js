const API_URL = (() => {
    if (typeof window !== 'undefined' && window.location) {
        const hostname = window.location.hostname;
        // file:// pages have no hostname; treat like local dev so fetch hits the API
        const isLocal =
            hostname === '' ||
            hostname === 'localhost' ||
            hostname === '127.0.0.1';
        if (!isLocal) {
            return '';
        }
    }
    if (typeof process !== 'undefined' && process.env && process.env.API_URL) {
        return process.env.API_URL;
    }
    return 'http://localhost:8000';
})();

let currentStep = 1;
const totalSteps = 6;

document.addEventListener('DOMContentLoaded', () => {
    initializeForm();
    setupEventListeners();
});

function initializeForm() {
    updateProgress();
    showStep(1);
}

function setupEventListeners() {
    const form = document.getElementById('gift-form');
    const nextBtn = document.getElementById('next-btn');
    const prevBtn = document.getElementById('prev-btn');
    const submitBtn = document.getElementById('submit-btn');
    const startOverBtn = document.getElementById('start-over-btn');
    const retryBtn = document.getElementById('retry-btn');

    nextBtn.addEventListener('click', handleNext);
    prevBtn.addEventListener('click', handlePrevious);
    form.addEventListener('submit', handleSubmit);
    startOverBtn.addEventListener('click', resetForm);
    retryBtn.addEventListener('click', resetForm);

    const radioInputs = document.querySelectorAll('input[type="radio"]');
    radioInputs.forEach(input => {
        input.addEventListener('change', () => {
            setTimeout(() => {
                if (currentStep < totalSteps && isStepValid(currentStep)) {
                    if (currentStep < totalSteps) {
                        handleNext();
                    }
                }
            }, 300);
        });
    });
}

function showStep(step) {
    document.querySelectorAll('.question-step').forEach(stepEl => {
        stepEl.classList.remove('active');
    });

    const currentStepEl = document.querySelector(`.question-step[data-step="${step}"]`);
    if (currentStepEl) {
        currentStepEl.classList.add('active');
    }

    const prevBtn = document.getElementById('prev-btn');
    const nextBtn = document.getElementById('next-btn');
    const submitBtn = document.getElementById('submit-btn');

    prevBtn.style.display = step > 1 ? 'inline-block' : 'none';
    
    if (step === totalSteps) {
        nextBtn.style.display = 'none';
        submitBtn.style.display = 'inline-block';
    } else {
        nextBtn.style.display = 'inline-block';
        submitBtn.style.display = 'none';
    }

    updateProgress();
}

function updateProgress() {
    const progress = (currentStep / totalSteps) * 100;
    document.getElementById('progress-fill').style.width = `${progress}%`;
    document.getElementById('progress-text').textContent = `Question ${currentStep} of ${totalSteps}`;
}

function isStepValid(step) {
    const stepEl = document.querySelector(`.question-step[data-step="${step}"]`);
    if (!stepEl) return false;

    const inputs = stepEl.querySelectorAll('input[required], textarea[required]');
    for (const input of inputs) {
        if (input.type === 'radio') {
            const name = input.name;
            const checked = stepEl.querySelector(`input[name="${name}"]:checked`);
            if (!checked) return false;
        } else {
            if (!input.value.trim()) return false;
        }
    }
    return true;
}

function handleNext() {
    if (isStepValid(currentStep)) {
        if (currentStep < totalSteps) {
            currentStep++;
            showStep(currentStep);
        }
    } else {
        alert('Please answer this question before continuing.');
    }
}

function handlePrevious() {
    if (currentStep > 1) {
        currentStep--;
        showStep(currentStep);
    }
}

function handleSubmit(e) {
    e.preventDefault();

    if (!isStepValid(currentStep)) {
        alert('Please complete all questions.');
        return;
    }

    const formData = {
        recipient: document.querySelector('input[name="recipient"]:checked')?.value || '',
        occasion: document.querySelector('input[name="occasion"]:checked')?.value || '',
        budget: document.querySelector('input[name="budget"]:checked')?.value || '',
        hobbies: document.querySelector('textarea[name="hobbies"]')?.value || '',
        pain_points: document.querySelector('textarea[name="pain_points"]')?.value || '',
        vibe: document.querySelector('input[name="vibe"]:checked')?.value || ''
    };

    showLoading();

    fetch(`${API_URL}/recommend`, {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
        },
        body: JSON.stringify(formData)
    })
    .then(response => {
        if (!response.ok) {
            throw new Error(`HTTP error! status: ${response.status}`);
        }
        return response.json();
    })
    .then(data => {
        if (data.error) {
            showError(data.error);
        } else {
            showResults(data.recommendations || []);
        }
    })
    .catch(error => {
        console.error('Error:', error);
        showError(`Failed to get recommendations: ${error.message}. Make sure the backend server is running on ${API_URL}`);
    });
}

function showLoading() {
    document.getElementById('question-form').style.display = 'none';
    document.getElementById('results').style.display = 'none';
    document.getElementById('error').style.display = 'none';
    document.getElementById('loading').style.display = 'block';
}

function showResults(recommendations) {
    document.getElementById('question-form').style.display = 'none';
    document.getElementById('loading').style.display = 'none';
    document.getElementById('error').style.display = 'none';
    document.getElementById('results').style.display = 'block';

    const recommendationsList = document.getElementById('recommendations-list');
    recommendationsList.innerHTML = '';

    if (recommendations.length === 0) {
        const noResults = document.createElement('p');
        noResults.className = 'no-results';
        noResults.textContent = 'No recommendations found. Try adjusting your preferences.';
        recommendationsList.appendChild(noResults);
        return;
    }

    recommendations.forEach((rec, index) => {
        const card = createRecommendationCard(rec, index);
        recommendationsList.appendChild(card);
    });
}

function createRecommendationCard(recommendation, index) {
    const card = document.createElement('div');
    card.className = 'recommendation-card';

    const imageUrl = recommendation.image_url || 'https://via.placeholder.com/300x300?text=No+Image';
    const title = recommendation.title || 'Untitled Product';
    const price = recommendation.price || 'N/A';
    const currency = recommendation.currency || '';
    const reasoning = recommendation.reasoning || 'This gift matches your preferences.';
    const purchaseUrl = recommendation.purchase_url || recommendation.url || '#';
    const judgeScore = (() => {
        const v = recommendation.judge_score;
        if (typeof v === 'number' && !Number.isNaN(v)) return v;
        if (typeof v === 'string' && v.trim() !== '') {
            const n = Number(v);
            if (!Number.isNaN(n)) return n;
        }
        return null;
    })();
    const matchScore = Number(recommendation.match_score) || 0;
    const pct = (x) => `${Math.round(Math.max(0, Math.min(1, x)) * 100)}%`;

    const cardImage = document.createElement('div');
    cardImage.className = 'card-image';
    
    const img = document.createElement('img');
    img.src = imageUrl;
    img.alt = title;
    img.onerror = function() {
        this.src = 'https://via.placeholder.com/300x300?text=No+Image';
    };
    cardImage.appendChild(img);
    
    const cardContent = document.createElement('div');
    cardContent.className = 'card-content';

    const scoreWrap = document.createElement('div');
    scoreWrap.className = 'card-scores';
    const ollamaBadge = document.createElement('div');
    ollamaBadge.className = 'score-badge score-badge--ollama';
    ollamaBadge.textContent =
        judgeScore !== null ? `Ollama - Judge: ${pct(judgeScore)}` : 'Ollama - Judge: —';
    const geminiBadge = document.createElement('div');
    geminiBadge.className = 'score-badge score-badge--gemini';
    geminiBadge.textContent =
        matchScore > 0 ? `Gemini-match: ${pct(matchScore)}` : 'Gemini-match: —';
    scoreWrap.appendChild(ollamaBadge);
    scoreWrap.appendChild(geminiBadge);
    cardContent.appendChild(scoreWrap);
    
    const h3 = document.createElement('h3');
    h3.textContent = title;
    cardContent.appendChild(h3);
    
    const cardPrice = document.createElement('div');
    cardPrice.className = 'card-price';
    cardPrice.textContent = `${currency}${price}`;
    cardContent.appendChild(cardPrice);
    
    const cardReasoning = document.createElement('p');
    cardReasoning.className = 'card-reasoning';
    cardReasoning.textContent = reasoning;
    cardContent.appendChild(cardReasoning);

    if (recommendation.judge_rationale) {
        const judgeRationale = document.createElement('p');
        judgeRationale.className = 'card-reasoning';
        judgeRationale.textContent = `Judge note: ${recommendation.judge_rationale}`;
        cardContent.appendChild(judgeRationale);
    }
    
    const purchaseLink = document.createElement('a');
    purchaseLink.href = purchaseUrl;
    purchaseLink.target = '_blank';
    purchaseLink.rel = 'noopener noreferrer';
    purchaseLink.className = 'btn btn-primary btn-block';
    purchaseLink.textContent = 'View on Amazon →';
    cardContent.appendChild(purchaseLink);
    
    card.appendChild(cardImage);
    card.appendChild(cardContent);

    return card;
}

function showError(message) {
    document.getElementById('question-form').style.display = 'none';
    document.getElementById('loading').style.display = 'none';
    document.getElementById('results').style.display = 'none';
    document.getElementById('error').style.display = 'block';
    document.getElementById('error-message').textContent = message;
}

function resetForm() {
    currentStep = 1;
    document.getElementById('gift-form').reset();
    document.getElementById('question-form').style.display = 'block';
    document.getElementById('results').style.display = 'none';
    document.getElementById('error').style.display = 'none';
    document.getElementById('loading').style.display = 'none';
    showStep(1);
}
