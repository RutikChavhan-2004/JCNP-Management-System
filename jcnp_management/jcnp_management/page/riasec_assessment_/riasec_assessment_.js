frappe.pages['riasec-assessment'].on_page_load = function(wrapper) {

    let page = frappe.ui.make_app_page({
        parent: wrapper,
        title: '',
        single_column: true
    });

    $(wrapper).find('.layout-main-section').html(`

        <div class="ri-page">

            <div class="ri-header">
                <div class="ri-brand">
                    <div class="ri-logo">JC</div>
                    <div>
                        <div class="ri-brand-name">JCNP</div>
                        <div class="ri-brand-subtitle">
                            Jain Career Navigation Programme
                        </div>
                    </div>
                </div>
            </div>

            <div class="ri-wrapper">

                <div id="ri-loading" class="ri-loading">
                    <div class="ri-spinner"></div>
                    <div>Loading your assessment...</div>
                </div>

                <div id="ri-error" class="ri-error"></div>

                <div id="ri-container" style="display:none;">

                    <div class="ri-intro">
                        <div class="ri-badge">
                            RIASEC CAREER INTEREST ASSESSMENT
                        </div>

                        <h1>Discover your career interests</h1>

                        <p>
                            Answer each question based on what feels most like you.
                        </p>
                    </div>

                    <div class="ri-progress-section">

                        <div class="ri-progress-top">
                            <span id="ri-progress-count">
                                Question 1 of 42
                            </span>

                            <span id="ri-progress-percent">
                                0%
                            </span>
                        </div>

                        <div class="ri-progress-track">
                            <div
                                id="ri-progress-bar"
                                class="ri-progress-bar">
                            </div>
                        </div>

                    </div>

                    <div class="ri-question-card">

                        <div class="ri-question-meta">

                            <span
                                id="ri-question-number"
                                class="ri-question-number">
                                Question 1
                            </span>

                            <span
                                id="ri-domain"
                                class="ri-domain">
                                Realistic
                            </span>

                        </div>

                        <h2
                            id="ri-question"
                            class="ri-question">
                            Loading question...
                        </h2>

                        <div class="ri-answer-section">

                            <div class="ri-answer-title">
                                How much do you agree?
                            </div>

                            <div class="ri-options">

                                <button
                                    type="button"
                                    class="ri-option"
                                    data-score="1">

                                    <span class="ri-score">1</span>

                                    <span class="ri-option-text">
                                        <strong>Strongly Disagree</strong>
                                        <small>Not like me at all</small>
                                    </span>

                                </button>

                                <button
                                    type="button"
                                    class="ri-option"
                                    data-score="2">

                                    <span class="ri-score">2</span>

                                    <span class="ri-option-text">
                                        <strong>Disagree</strong>
                                        <small>Usually not like me</small>
                                    </span>

                                </button>

                                <button
                                    type="button"
                                    class="ri-option"
                                    data-score="3">

                                    <span class="ri-score">3</span>

                                    <span class="ri-option-text">
                                        <strong>Agree</strong>
                                        <small>Usually like me</small>
                                    </span>

                                </button>

                                <button
                                    type="button"
                                    class="ri-option"
                                    data-score="4">

                                    <span class="ri-score">4</span>

                                    <span class="ri-option-text">
                                        <strong>Strongly Agree</strong>
                                        <small>Very much like me</small>
                                    </span>

                                </button>

                            </div>

                        </div>

                        <div class="ri-navigation">

                            <button
                                type="button"
                                id="ri-prev"
                                class="ri-btn ri-btn-secondary"
                                disabled>
                                ← Previous
                            </button>

                            <button
                                type="button"
                                id="ri-next"
                                class="ri-btn ri-btn-primary">
                                Next →
                            </button>

                            <button
                                type="button"
                                id="ri-submit"
                                class="ri-btn ri-btn-submit"
                                style="display:none;">
                                Submit Assessment
                            </button>

                        </div>

                    </div>

                </div>

                <div
                    id="ri-result"
                    class="ri-result"
                    style="display:none;">

                    <div class="ri-result-icon">✓</div>

                    <div class="ri-result-badge">
                        ASSESSMENT COMPLETED
                    </div>

                    <h1>Great job!</h1>

                    <p>
                        Your RIASEC Career Interest Assessment
                        has been completed successfully.
                    </p>

                    <div class="ri-result-grid">

                        <div class="ri-result-card">
                            <span>Top Interest</span>
                            <strong id="ri-result-domain">-</strong>
                        </div>

                        <div class="ri-result-card">
                            <span>Profile</span>
                            <strong id="ri-result-band">-</strong>
                        </div>

                    </div>

                </div>

            </div>

        </div>
    `);

    // =========================================================
    // CSS
    // =========================================================

    $('<style>').text(`

        .ri-page {
            min-height: 100vh;
            background: #f7f8fc;
            color: #172033;
            font-family:
                Inter,
                -apple-system,
                BlinkMacSystemFont,
                "Segoe UI",
                sans-serif;
        }

        .ri-header {
            height: 72px;
            background: #fff;
            border-bottom: 1px solid #e8eaf0;
            display: flex;
            align-items: center;
            padding: 0 32px;
        }

        .ri-brand {
            display: flex;
            align-items: center;
            gap: 12px;
        }

        .ri-logo {
            width: 40px;
            height: 40px;
            border-radius: 10px;
            background: #1f3c88;
            color: white;
            display: flex;
            align-items: center;
            justify-content: center;
            font-weight: 700;
        }

        .ri-brand-name {
            font-size: 17px;
            font-weight: 700;
        }

        .ri-brand-subtitle {
            font-size: 11px;
            color: #7a8294;
        }

        .ri-wrapper {
            width: min(900px, calc(100% - 32px));
            margin: 42px auto 70px;
        }

        .ri-intro {
            text-align: center;
            margin-bottom: 30px;
        }

        .ri-badge {
            display: inline-block;
            font-size: 11px;
            font-weight: 700;
            letter-spacing: 1.2px;
            color: #3156a3;
            background: #edf2ff;
            padding: 7px 12px;
            border-radius: 20px;
            margin-bottom: 13px;
        }

        .ri-intro h1 {
            margin: 0;
            font-size: 31px;
            color: #18243b;
        }

        .ri-intro p {
            margin-top: 9px;
            color: #737c90;
        }

        .ri-progress-section {
            background: #fff;
            padding: 18px 20px;
            border-radius: 14px;
            border: 1px solid #e6e9f0;
            margin-bottom: 18px;
        }

        .ri-progress-top {
            display: flex;
            justify-content: space-between;
            font-size: 13px;
            font-weight: 600;
            color: #586176;
            margin-bottom: 10px;
        }

        .ri-progress-track {
            height: 8px;
            background: #edf0f5;
            border-radius: 20px;
            overflow: hidden;
        }

        .ri-progress-bar {
            height: 100%;
            width: 0%;
            background: #3156a3;
            transition: width .3s ease;
        }

        .ri-question-card,
        .ri-result {
            background: #fff;
            border: 1px solid #e5e8ef;
            border-radius: 18px;
            padding: 36px;
            box-shadow: 0 8px 30px rgba(25,35,55,.05);
        }

        .ri-question-meta {
            display: flex;
            justify-content: space-between;
            margin-bottom: 22px;
        }

        .ri-question-number {
            font-size: 13px;
            font-weight: 700;
            color: #687188;
        }

        .ri-domain {
            font-size: 12px;
            font-weight: 700;
            color: #3156a3;
            background: #edf2ff;
            padding: 7px 12px;
            border-radius: 20px;
        }

        .ri-question {
            font-size: 25px;
            line-height: 1.45;
            color: #18243b;
            margin-bottom: 32px;
        }

        .ri-answer-section {
            border-top: 1px solid #edf0f4;
            padding-top: 25px;
        }

        .ri-answer-title {
            font-size: 13px;
            font-weight: 700;
            color: #5f687b;
            margin-bottom: 14px;
        }

        .ri-options {
            display: grid;
            grid-template-columns: 1fr 1fr;
            gap: 12px;
        }

        .ri-option {
            min-height: 82px;
            background: #fff;
            border: 2px solid #e3e7ef;
            border-radius: 13px;
            padding: 14px 16px;
            display: flex;
            align-items: center;
            gap: 14px;
            text-align: left;
            cursor: pointer;
        }

        .ri-option:hover {
            border-color: #8da3d2;
            background: #f8faff;
        }

        .ri-option.selected {
            border-color: #3156a3;
            background: #eef3ff;
        }

        .ri-score {
            width: 42px;
            height: 42px;
            min-width: 42px;
            border-radius: 50%;
            background: #f0f2f6;
            display: flex;
            align-items: center;
            justify-content: center;
            font-weight: 750;
        }

        .ri-option.selected .ri-score {
            background: #3156a3;
            color: white;
        }

        .ri-option-text {
            display: flex;
            flex-direction: column;
            gap: 4px;
        }

        .ri-option-text strong {
            font-size: 14px;
        }

        .ri-option-text small {
            font-size: 12px;
            color: #858da0;
        }

        .ri-navigation {
            display: flex;
            justify-content: space-between;
            margin-top: 32px;
            padding-top: 25px;
            border-top: 1px solid #edf0f4;
        }

        .ri-btn {
            border: none;
            border-radius: 10px;
            padding: 12px 22px;
            font-weight: 700;
            cursor: pointer;
        }

        .ri-btn-secondary {
            background: #f0f2f6;
        }

        .ri-btn-primary,
        .ri-btn-submit {
            background: #3156a3;
            color: white;
        }

        .ri-loading {
            text-align: center;
            padding: 80px 20px;
            color: #737c90;
        }

        .ri-spinner {
            width: 34px;
            height: 34px;
            border: 3px solid #e5e9f1;
            border-top-color: #3156a3;
            border-radius: 50%;
            animation: ri-spin .8s linear infinite;
            margin: 0 auto 14px;
        }

        @keyframes ri-spin {
            to { transform: rotate(360deg); }
        }

        .ri-error {
            display: none;
            background: #fff0f0;
            color: #b42323;
            padding: 15px;
            border-radius: 10px;
        }

        .ri-result {
            text-align: center;
        }

        .ri-result-icon {
            width: 64px;
            height: 64px;
            border-radius: 50%;
            background: #eaf7ef;
            color: #21874a;
            display: flex;
            align-items: center;
            justify-content: center;
            margin: 0 auto 18px;
            font-size: 28px;
        }

        .ri-result-badge {
            display: inline-block;
            color: #21874a;
            background: #eaf7ef;
            padding: 7px 12px;
            border-radius: 20px;
            font-size: 11px;
            font-weight: 700;
        }

        .ri-result-grid {
            display: grid;
            grid-template-columns: 1fr 1fr;
            gap: 12px;
        }

        .ri-result-card {
            border: 1px solid #e5e8ef;
            border-radius: 12px;
            padding: 18px;
            text-align: left;
        }

        .ri-result-card span {
            display: block;
            color: #7b8497;
            font-size: 12px;
            margin-bottom: 7px;
        }

        @media(max-width:700px) {

            .ri-header {
                padding: 0 18px;
            }

            .ri-wrapper {
                width: calc(100% - 20px);
                margin-top: 25px;
            }

            .ri-question-card {
                padding: 23px 18px;
            }

            .ri-question {
                font-size: 21px;
            }

            .ri-options {
                grid-template-columns: 1fr;
            }

            .ri-result-grid {
                grid-template-columns: 1fr;
            }
        }

    `).appendTo('head');


    // =========================================================
    // VARIABLES
    // =========================================================

    let assessment = null;
    let questions = [];
    let answers = {};
    let currentIndex = 0;


    // =========================================================
    // ERROR
    // =========================================================

    function show_error(message) {

        $('#ri-loading').hide();
        $('#ri-container').hide();

        $('#ri-error')
            .text(message)
            .show();
    }


    // =========================================================
    // PROGRESS
    // =========================================================

    function update_progress() {

        if (!questions.length) return;

        let current = currentIndex + 1;

        let percentage = Math.round(
            (currentIndex / questions.length) * 100
        );

        $('#ri-progress-count').text(
            `Question ${current} of ${questions.length}`
        );

        $('#ri-progress-percent').text(
            `${percentage}%`
        );

        $('#ri-progress-bar').css(
            'width',
            `${percentage}%`
        );
    }


    // =========================================================
    // RENDER
    // =========================================================

    function render_question() {

        let question = questions[currentIndex];

        if (!question) return;

        $('#ri-question-number').text(
            `Question ${currentIndex + 1}`
        );

        $('#ri-domain').text(
            question.domain || ''
        );

        $('#ri-question').text(
            question.question || ''
        );

        $('.ri-option').removeClass('selected');

        let saved = answers[question.name];

        if (saved) {

            $(
                `.ri-option[data-score="${saved}"]`
            ).addClass('selected');

        }

        $('#ri-prev').prop(
            'disabled',
            currentIndex === 0
        );

        if (
            currentIndex === questions.length - 1
        ) {

            $('#ri-next').hide();
            $('#ri-submit').show();

        } else {

            $('#ri-next').show();
            $('#ri-submit').hide();

        }

        update_progress();
    }


    // =========================================================
    // SAVE ANSWER
    // =========================================================

    function save_answer(itemName, score) {

        return frappe.call({

            method:
                'jcnp_management.api.save_riasec_answer',

            args: {

                item_name: itemName,

                score: score

            }

        });
    }


    // =========================================================
    // START
    // =========================================================

    function start_assessment() {

        frappe.call({

            method:
                'jcnp_management.api.start_riasec_assessment',

            freeze: true,

            freeze_message:
                'Starting assessment...'

        }).then(function(r) {

            if (
                !r.message ||
                !r.message.success
            ) {

                show_error(
                    'Unable to start RIASEC Assessment.'
                );

                return;
            }

            load_assessment();

        }).catch(function(error) {

            show_error(
                error.message ||
                'Unable to start assessment.'
            );

        });
    }


    // =========================================================
    // LOAD
    // =========================================================

    function load_assessment() {

        frappe.call({

            method:
                'jcnp_management.api.get_riasec_assessment',

            freeze: true,

            freeze_message:
                'Loading questions...'

        }).then(function(r) {

            if (
                !r.message ||
                !r.message.success
            ) {

                show_error(
                    'Unable to load RIASEC Assessment.'
                );

                return;
            }

            assessment = r.message;

            questions =
                r.message.questions || [];

            if (!questions.length) {

                show_error(
                    'No RIASEC questions found.'
                );

                return;
            }

            questions.forEach(function(question) {

                if (
                    question.score !== null &&
                    question.score !== undefined
                ) {

                    answers[question.name] =
                        parseInt(
                            question.score,
                            10
                        );

                }

            });

            $('#ri-loading').hide();
            $('#ri-error').hide();
            $('#ri-container').show();

            render_question();

        }).catch(function(error) {

            show_error(
                error.message ||
                'Unable to load assessment.'
            );

        });
    }


    // =========================================================
    // OPTION CLICK
    // =========================================================

    $(wrapper).on(
        'click',
        '.ri-option',
        function() {

            let question =
                questions[currentIndex];

            if (!question) return;

            let score =
                parseInt(
                    $(this).attr('data-score'),
                    10
                );

            answers[question.name] = score;

            $('.ri-option')
                .removeClass('selected');

            $(this).addClass('selected');

            save_answer(
                question.name,
                score
            );

        }
    );


    // =========================================================
    // PREVIOUS
    // =========================================================

    $(wrapper).on(
        'click',
        '#ri-prev',
        function() {

            if (currentIndex <= 0) return;

            currentIndex--;

            render_question();

        }
    );


    // =========================================================
    // NEXT
    // =========================================================

    $(wrapper).on(
        'click',
        '#ri-next',
        function() {

            let question =
                questions[currentIndex];

            if (!question) return;

            if (
                answers[question.name] === undefined
            ) {

                frappe.msgprint(
                    'Please select an answer first.'
                );

                return;
            }

            currentIndex++;

            render_question();

        }
    );


    // =========================================================
    // SUBMIT
    // =========================================================

    $(wrapper).on(
        'click',
        '#ri-submit',
        function() {

            let unanswered =
                questions.filter(function(q) {

                    return (
                        answers[q.name] === undefined
                    );

                });

            if (unanswered.length) {

                frappe.msgprint(
                    `Please answer all ${unanswered.length} remaining question(s).`
                );

                return;
            }

            let answerList =
                questions.map(function(q) {

                    return {

                        question: q.name,

                        score: answers[q.name]

                    };

                });

            frappe.confirm(

                'Are you sure you want to submit your RIASEC Assessment?',

                function() {

                    frappe.call({

                        method:
                            'jcnp_management.api.submit_riasec_assessment',

                        args: {

                            assessment:
                                assessment.assessment,

                            answers:
                                JSON.stringify(
                                    answerList
                                )

                        },

                        freeze: true,

                        freeze_message:
                            'Submitting your assessment...'

                    }).then(function(r) {

                        if (
                            !r.message ||
                            !r.message.success
                        ) {

                            frappe.msgprint(
                                'Submission failed.'
                            );

                            return;
                        }

                        $('#ri-container').hide();

                        $('#ri-result').show();

                        $('#ri-progress-count').text(
                            'Assessment Completed'
                        );

                        $('#ri-progress-percent').text(
                            '100%'
                        );

                        $('#ri-progress-bar').css(
                            'width',
                            '100%'
                        );

                        $('#ri-result-domain').text(
                            r.message.top_riasec_domain ||
                            r.message.top_domain ||
                            '-'
                        );

                        $('#ri-result-band').text(
                            r.message.profile_band ||
                            '-'
                        );

                    }).catch(function(error) {

                        frappe.msgprint(
                            error.message ||
                            'Unable to submit assessment.'
                        );

                    });

                }
            );
        }
    );


    // START

    start_assessment();

};