frappe.ready(function () {

    console.log("JCNP MI Assessment JS LOADED");

    let assessment = null;
    let questions = [];
    let answers = {};
    let currentIndex = 0;


    // =========================================================
    // ERROR
    // =========================================================

    function show_error(message) {

        $("#mi-loading").hide();

        $("#mi-assessment-container").hide();

        $("#mi-result").hide();

        $("#mi-error")
            .text(message)
            .show();
    }


    // =========================================================
    // PROGRESS
    // =========================================================

    function update_progress() {

        if (!questions.length) {
            return;
        }

        const current = currentIndex + 1;

        const percentage = Math.round(
            (currentIndex / questions.length) * 100
        );

        $("#mi-progress-count").text(
            `Question ${current} of ${questions.length}`
        );

        $("#mi-progress-percent").text(
            `${percentage}%`
        );

        $("#mi-progress-bar").css(
            "width",
            `${percentage}%`
        );
    }


    // =========================================================
    // RENDER QUESTION
    // =========================================================

    function render_question() {

        if (!questions.length) {

            show_error(
                "No MI Assessment questions found."
            );

            return;
        }

        const question =
            questions[currentIndex];

        console.log(
            "Rendering:",
            currentIndex + 1,
            question
        );


        // Question number

        $("#mi-question-number").text(
            `Question ${currentIndex + 1}`
        );


        // Domain

        $("#mi-domain").text(
            question.domain || ""
        );


        // Question

        $("#mi-question").text(
            question.question || ""
        );


        // Remove previous selected state

        $(".mi-option").removeClass("selected");


        // Restore saved answer

        const savedScore =
            answers[question.name];

        if (
            savedScore !== undefined &&
            savedScore !== null
        ) {

            $(
                `.mi-option[data-score="${savedScore}"]`
            ).addClass("selected");
        }


        // Previous

        $("#mi-prev").prop(
            "disabled",
            currentIndex === 0
        );


        // Next / Submit

        if (
            currentIndex ===
            questions.length - 1
        ) {

            $("#mi-next").hide();

            $("#mi-submit").show();

        } else {

            $("#mi-next").show();

            $("#mi-submit").hide();
        }


        update_progress();
    }


    // =========================================================
    // SAVE ANSWER
    // =========================================================

    function save_answer(
        itemName,
        score
    ) {

        console.log(
            "Saving:",
            itemName,
            score
        );

        return frappe.call({

            method:
                "jcnp_management.api.save_mi_answer",

            args: {

                item_name:
                    itemName,

                score:
                    score
            },

            freeze: false

        }).then(function (r) {

            console.log(
                "Answer saved:",
                r
            );

            return r;

        }).catch(function (error) {

            console.error(
                "Answer save failed:",
                error
            );

            frappe.show_alert({
                message:
                    "Answer could not be saved.",
                indicator:
                    "red"
            });

        });
    }


    // =========================================================
    // START
    // =========================================================

    function start_assessment() {

        console.log(
            "Starting MI Assessment..."
        );

        frappe.call({

            method:
                "jcnp_management.api.start_mi_assessment",

            freeze: true,

            freeze_message:
                "Starting assessment..."

        }).then(function (r) {

            console.log(
                "Start response:",
                r
            );

            if (
                !r.message ||
                !r.message.success
            ) {

                show_error(
                    "Unable to start the MI Assessment."
                );

                return;
            }

            load_assessment();

        }).catch(function (error) {

            console.error(
                "Start failed:",
                error
            );

            show_error(
                error.message ||
                "Unable to start the MI Assessment."
            );
        });
    }


    // =========================================================
    // LOAD ASSESSMENT
    // =========================================================

    function load_assessment() {

        console.log(
            "Loading MI Assessment..."
        );

        frappe.call({

            method:
                "jcnp_management.api.get_mi_assessment",

            freeze: true,

            freeze_message:
                "Loading questions..."

        }).then(function (r) {

            console.log(
                "Assessment response:",
                r
            );

            if (
                !r.message ||
                !r.message.success
            ) {

                show_error(
                    "Unable to load the assessment."
                );

                return;
            }


            assessment =
                r.message;

            questions =
                r.message.questions || [];


            console.log(
                "Questions:",
                questions.length
            );


            if (!questions.length) {

                show_error(
                    "No questions are available."
                );

                return;
            }


            // Restore answers

            questions.forEach(
                function (question) {

                    if (
                        question.score !== null &&
                        question.score !== undefined
                    ) {

                        answers[
                            question.name
                        ] = parseInt(
                            question.score,
                            10
                        );
                    }
                }
            );


            $("#mi-loading").hide();

            $("#mi-error").hide();

            $("#mi-result").hide();

            $("#mi-assessment-container")
                .show();


            render_question();

        }).catch(function (error) {

            console.error(
                "Load assessment failed:",
                error
            );

            show_error(
                error.message ||
                "Unable to load MI Assessment."
            );
        });
    }


    // =========================================================
    // ANSWER CLICK
    // =========================================================

    $(document).on(
        "click",
        ".mi-option",
        function (e) {

            e.preventDefault();

            e.stopPropagation();


            const button =
                $(this);


            const score =
                parseInt(
                    button.attr("data-score"),
                    10
                );


            const question =
                questions[currentIndex];


            console.log(
                "OPTION CLICKED:",
                score
            );


            if (!question) {

                console.error(
                    "Question not found"
                );

                return;
            }


            if (![1, 2, 3, 4].includes(score)) {

                console.error(
                    "Invalid score:",
                    score
                );

                return;
            }


            // Store locally

            answers[
                question.name
            ] = score;


            // Highlight

            $(".mi-option")
                .removeClass("selected");

            button.addClass("selected");


            // Save backend

            save_answer(
                question.name,
                score
            );


            console.log(
                "Selected:",
                question.question,
                score
            );
        }
    );


    // =========================================================
    // PREVIOUS
    // =========================================================

    $(document).on(
        "click",
        "#mi-prev",
        function (e) {

            e.preventDefault();

            if (currentIndex <= 0) {
                return;
            }

            currentIndex--;

            render_question();
        }
    );


    // =========================================================
    // NEXT
    // =========================================================

    $(document).on(
        "click",
        "#mi-next",
        function (e) {

            e.preventDefault();


            const question =
                questions[currentIndex];


            if (!question) {
                return;
            }


            const answer =
                answers[question.name];


            if (
                answer === undefined ||
                answer === null
            ) {

                frappe.msgprint({

                    title:
                        "Answer Required",

                    message:
                        "Please select an answer before continuing.",

                    indicator:
                        "orange"
                });

                return;
            }


            if (
                currentIndex <
                questions.length - 1
            ) {

                currentIndex++;

                render_question();
            }
        }
    );


    // =========================================================
    // SUBMIT BUTTON
    // =========================================================

    $(document).on(
        "click",
        "#mi-submit",
        function (e) {

            e.preventDefault();


            const unanswered =
                questions.filter(
                    function (question) {

                        return (
                            answers[
                                question.name
                            ] === undefined ||
                            answers[
                                question.name
                            ] === null
                        );
                    }
                );


            if (unanswered.length) {

                frappe.msgprint({

                    title:
                        "Incomplete Assessment",

                    message:
                        `Please answer all questions. ${unanswered.length} question(s) remaining.`,

                    indicator:
                        "orange"
                });

                return;
            }


            const answerList =
                questions.map(
                    function (question) {

                        return {

                            question:
                                question.name,

                            score:
                                answers[
                                    question.name
                                ]
                        };
                    }
                );


            frappe.confirm(

                "Are you sure you want to submit your MI Assessment?",

                function () {

                    submit_assessment(
                        answerList
                    );
                }
            );
        }
    );


    // =========================================================
    // SUBMIT API
    // =========================================================

    function submit_assessment(
        answerList
    ) {

        console.log(
            "Submitting:",
            answerList
        );


        frappe.call({

            method:
                "jcnp_management.api.submit_mi_assessment",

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
                "Submitting your assessment..."

        }).then(function (r) {

            console.log(
                "Submit response:",
                r
            );


            if (
                !r.message ||
                !r.message.success
            ) {

                frappe.msgprint({

                    title:
                        "Submission Failed",

                    message:
                        "Assessment submission failed.",

                    indicator:
                        "red"
                });

                return;
            }


            show_result(
                r.message
            );

        }).catch(function (error) {

            console.error(
                "Submit failed:",
                error
            );

            frappe.msgprint({

                title:
                    "Error",

                message:
                    error.message ||
                    "Unable to submit assessment.",

                indicator:
                    "red"
            });
        });
    }


    // =========================================================
    // RESULT
    // =========================================================

    function show_result(
        result
    ) {

        console.log(
            "MI RESULT:",
            result
        );


        // Hide assessment

        $("#mi-assessment-container")
            .hide();


        // Show result

        $("#mi-result")
            .show();


        // Progress

        $("#mi-progress-count")
            .text(
                "Assessment Completed"
            );

        $("#mi-progress-percent")
            .text("100%");

        $("#mi-progress-bar")
            .css(
                "width",
                "100%"
            );


        // Result values

        $("#mi-result-score")
            .text(
                result.total_score ?? "-"
            );


        $("#mi-result-percentage")
            .text(
                result.percentage !== undefined
                    ? `${result.percentage}%`
                    : "-"
            );


        $("#mi-result-domain")
            .text(
                result.top_mi_domain ||
                "-"
            );


        $("#mi-result-band")
            .text(
                result.profile_band ||
                "-"
            );
    }


    // =========================================================
    // START
    // =========================================================

    start_assessment();

});