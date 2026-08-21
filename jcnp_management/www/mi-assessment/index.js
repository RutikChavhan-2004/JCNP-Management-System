frappe.ready(function () {

    console.log("JCNP MI Assessment JS LOADED");

    let assessment = null;
    let questions = [];
    let answers = {};
    let currentIndex = 0;

    const miDescriptions = {
        "Linguistic": "Learning through words, reading, writing and explaining ideas.",
        "Logical-Mathematical": "Learning through patterns, reasoning, systems and problem solving.",
        "Spatial": "Learning through images, diagrams, visualisation and design.",
        "Bodily-Kinesthetic": "Learning through movement, practice, building and direct experience.",
        "Musical": "Learning through rhythm, sound, tone and musical patterns.",
        "Interpersonal": "Learning through discussion, teamwork and understanding other people.",
        "Intrapersonal": "Learning through reflection, independent goals and self-awareness.",
        "Naturalistic": "Learning through observation, classification and the natural world."
    };

    function format_date(value) {
        if (!value) return "";
        const date = new Date(value);
        return Number.isNaN(date.getTime())
            ? String(value)
            : date.toLocaleDateString("en-IN", { day: "numeric", month: "long", year: "numeric" });
    }

    function load_portal_context() {
        frappe.call({ method: "jcnp_management.api.get_student_dashboard" })
            .then(function (r) {
                const data = r.message || {};
                const student = data.student || {};
                const name = student.full_name || "Student";
                $("#mi-student-name").text(name);
                $("#mi-student-avatar").text(name.split(/\s+/).filter(Boolean).map(function (part) {
                    return part.charAt(0);
                }).slice(0, 2).join("").toUpperCase() || "S");
                $("#mi-student-class").text(`Student${student.class ? ` · Class ${student.class}` : ""}`);
                $("#mi-side-code").text((data.holland_code || {}).code || "—");
                $("#mi-side-types").text((data.holland_code || {}).label || "Assessment pending");
                const top = (data.top_intelligences || [])[0];
                $("#mi-side-top").text(top ? `${top.name} ${(Number(top.percentage) / 25).toFixed(1)}` : "—");
            })
            .catch(function (error) {
                console.warn("Unable to load portal header", error);
            });
    }

    $(document).on("click", "#mi-export", function () {
        window.print();
    });


    // =========================================================
    // SHOW ERROR
    // =========================================================

    function show_error(message) {

        console.error(message);

        $("#mi-loading").hide();
        $("#mi-app").hide();

        frappe.msgprint({
            title: "MI Assessment",
            message: message,
            indicator: "red"
        });
    }


    // =========================================================
    // UPDATE PROGRESS
    // =========================================================

    function update_progress() {

        if (!questions.length) {
            return;
        }

        const current = currentIndex + 1;

        const percentage = Math.round(
            (current / questions.length) * 100
        );

        $("#mi-progress")
            .text(
                `Question ${current} of ${questions.length}`
            );

        $("#mi-progress-percent")
            .text(
                `${percentage}%`
            );

        $("#mi-progress-bar")
            .css(
                "width",
                `${percentage}%`
            );
    }


    // =========================================================
    // RENDER OPTIONS
    // =========================================================

    function render_options(question) {

        const options = [
            {
                score: 1,
                label: "Strongly Disagree"
            },
            {
                score: 2,
                label: "Disagree"
            },
            {
                score: 3,
                label: "Agree"
            },
            {
                score: 4,
                label: "Strongly Agree"
            }
        ];

        const container =
            $("#mi-options");

        container.empty();

        options.forEach(function (option) {

            const checked =
                answers[question.name] === option.score
                    ? "checked"
                    : "";

            const html = `
                <label class="mi-option"
                       data-score="${option.score}">

                    <input
                        type="radio"
                        name="mi-answer"
                        value="${option.score}"
                        ${checked}
                    >

                    <div class="mi-option-content">

                        <div class="mi-option-score">
                            ${option.score}
                        </div>

                        <div class="mi-option-label">
                            ${option.label}
                        </div>

                    </div>

                </label>
            `;

            container.append(html);
        });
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
            "Rendering question:",
            currentIndex + 1,
            question
        );


        $("#mi-domain")
            .text(
                question.domain || ""
            );


        $("#mi-question")
            .text(
                question.question || ""
            );


        render_options(question);

        update_progress();


        $("#mi-prev")
            .prop(
                "disabled",
                currentIndex === 0
            );


        if (
            currentIndex ===
            questions.length - 1
        ) {

            $("#mi-next")
                .hide();

            $("#mi-submit")
                .show();

        } else {

            $("#mi-next")
                .show();

            $("#mi-submit")
                .hide();
        }
    }


    // =========================================================
    // SAVE ANSWER
    // =========================================================

    function save_answer(
        itemName,
        score
    ) {

        console.log(
            "Saving answer:",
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
    // START ASSESSMENT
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
                "Start assessment failed:",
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

            if (assessment.status === "Completed") {
                show_completed_result(assessment);
                return;
            }

            questions =
                r.message.questions || [];

            console.log(
                "Questions loaded:",
                questions.length
            );

            if (!questions.length) {

                show_error(
                    "No questions are available."
                );

                return;
            }


            // Restore saved answers

            questions.forEach(
                function (question) {

                    if (
                        question.score !==
                        null &&
                        question.score !==
                        undefined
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


            // Hide loading

            $("#mi-loading")
                .hide();


            // Show app

            $("#mi-app")
                .show();


            currentIndex = 0;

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
        "#mi-options .mi-option",
        function (e) {

            e.preventDefault();

            const button =
                $(this);

            const score =
                parseInt(
                    button.attr("data-score"),
                    10
                );

            const question =
                questions[currentIndex];


            if (!question) {

                console.error(
                    "Current question not found"
                );

                return;
            }


            console.log(
                "MI OPTION CLICKED:",
                score
            );


            if (
                ![1, 2, 3, 4].includes(score)
            ) {

                return;
            }


            // Save locally

            answers[
                question.name
            ] = score;


            // Visual selection

            $("#mi-options .mi-option")
                .removeClass("selected");

            button.addClass("selected");


            // Check radio

            button
                .find("input")
                .prop("checked", true);


            // Save backend

            save_answer(
                question.name,
                score
            );


            console.log(
                "Selected answer:",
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

            if (
                currentIndex <= 0
            ) {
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
    // SUBMIT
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


            if (
                unanswered.length
            ) {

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

    function show_completed_result(result) {
        $("#mi-loading").hide();
        $("#mi-progress").text("Assessment Completed");
        const completed = format_date(result.completed_on);
        $("#mi-completion-note")
            .text(`Completed${completed ? ` ${completed}` : ""} · ${result.count || (result.questions || []).length} of ${result.count || (result.questions || []).length} questions answered · scored on a 1–4 scale where 1 = not like me and 4 = very much like me.`)
            .prop("hidden", false);

        const grouped = {};
        (result.questions || []).forEach(function (question) {
            const domain = question.domain || "Other";
            if (!grouped[domain]) grouped[domain] = { total: 0, count: 0 };
            if (question.score !== null && question.score !== undefined) {
                grouped[domain].total += Number(question.score) || 0;
                grouped[domain].count += 1;
            }
        });
        const scores = Object.keys(grouped).map(function (domain) {
            const item = grouped[domain];
            return { name: domain, score: item.count ? item.total / item.count : 0 };
        }).sort(function (a, b) { return b.score - a.score; });

        const scoresBody = $("<div>", { class: "mi-card-body" });
        scores.forEach(function (item, index) {
            const band = item.score >= 3 ? "High" : item.score >= 2 ? "Moderate" : "Emerging";
            const row = $("<div>", { class: `score-row${index < 3 ? " top-score" : ""}` });
            row.append(
                $("<div>", { class: "score-top" }).append(
                    $("<span>", { class: "score-name", text: item.name }),
                    $("<span>", { class: "score-band", text: band }),
                    $("<span>", { class: "score-value", text: `${item.score.toFixed(2)} / 4` })
                ),
                $("<div>", { class: "score-track" }).append(
                    $("<i>").css("width", `${Math.min(100, item.score * 25)}%`)
                ),
                $("<div>", { class: "score-desc", text: miDescriptions[item.name] || "A part of your learning and thinking profile." })
            );
            scoresBody.append(row);
        });
        const scoresCard = $("<section>", { class: "mi-card" }).append(
            $("<div>", { class: "mi-card-head" }).append(
                $("<h3>", { text: "Your scores" }),
                $("<small>", { text: "highest first" })
            ),
            scoresBody
        );

        const topNames = scores.slice(0, 3).map(function (item) { return item.name; });
        const insight = topNames.length
            ? `Your strongest preferences are ${topNames.join(", ")}. These scores suggest the learning approaches that may feel most natural to you; they are preferences, not limits on your ability.`
            : "Your score profile will help you understand the learning approaches that feel most natural to you.";
        const insightCard = $("<section>", { class: "mi-card" }).append(
            $("<div>", { class: "mi-card-head" }).append($("<h3>", { text: "What stands out" })),
            $("<div>", { class: "mi-card-body" }).append($("<p>", { class: "mi-insight", text: insight }))
        );

        const tbody = $("<tbody>");
        (result.questions || []).forEach(function (question) {
            tbody.append($("<tr>").append(
                $("<td>", { text: question.question || "—" }),
                $("<td>", { text: question.domain || "—" }),
                $("<td>", { text: question.score == null ? "—" : String(question.score) })
            ));
        });
        const responsesCard = $("<section>", { class: "mi-card" }).append(
            $("<div>", { class: "mi-card-head" }).append(
                $("<h3>", { text: "Item responses" }),
                $("<small>", { text: `${(result.questions || []).length} answers` })
            ),
            $("<div>", { class: "mi-card-body" }).append(
                $("<div>", { class: "mi-table-wrap" }).append(
                    $("<table>", { class: "mi-table" }).append(
                        $("<thead>").append($("<tr>").append(
                            $("<th>", { text: "Statement" }),
                            $("<th>", { text: "Category" }),
                            $("<th>", { text: "Score" })
                        )),
                        tbody
                    )
                )
            )
        );
        const back = $("<a>", { class: "mi-btn mi-back", href: "/student-dashboard", text: "← Back to dashboard" });
        $("#mi-app").empty().append(scoresCard, insightCard, responsesCard, back).show();
    }

    function show_result(result) {

        $("#mi-app")
            .hide();

        $("#mi-progress")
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

        frappe.msgprint({
            title:
                "Assessment Completed",

            message:
                "Your MI Assessment has been submitted successfully.",

            indicator:
                "green"
        });

        load_assessment();
    }


    // =========================================================
    // START
    // =========================================================

    load_portal_context();
    start_assessment();

});
