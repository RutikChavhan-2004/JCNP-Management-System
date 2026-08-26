frappe.ready(function () {

    console.log("JCNP RIASEC Assessment JS LOADED");

    let assessment = null;
    let questions = [];
    let answers = {};
    let currentIndex = 0;

    const riasecMeta = {
        "Realistic": { code: "R", description: "Practical, hands-on work with tools, machines or the physical world." },
        "Investigative": { code: "I", description: "Analytical work involving ideas, research, discovery and problem solving." },
        "Artistic": { code: "A", description: "Creative work involving expression, design, language and original ideas." },
        "Social": { code: "S", description: "People-centred work involving teaching, helping, guiding and collaboration." },
        "Enterprising": { code: "E", description: "Work involving initiative, leadership, persuasion and organising people." },
        "Conventional": { code: "C", description: "Structured work involving detail, information, systems and organisation." }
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
                $("#riasec-student-name").text(name);
                $("#riasec-student-avatar").text(name.split(/\s+/).filter(Boolean).map(function (part) {
                    return part.charAt(0);
                }).slice(0, 2).join("").toUpperCase() || "S");
                $("#riasec-student-class").text(`Student${student.class ? ` · Class ${student.class}` : ""}`);
                $("#riasec-side-code").text((data.holland_code || {}).code || "—");
                $("#riasec-side-types").text((data.holland_code || {}).label || "Assessment pending");
                const top = (data.top_intelligences || [])[0];
                $("#riasec-side-top").text(top ? `${top.name} ${(Number(top.percentage) / 25).toFixed(1)}` : "—");
            })
            .catch(function (error) {
                console.warn("Unable to load portal header", error);
            });
    }

    $(document).on("click", "#riasec-export", function () {
        window.print();
    });


    // =========================================================
    // SHOW ERROR
    // =========================================================

    function show_error(message) {

        console.error(message);

        $("#riasec-loading").hide();
        $("#riasec-app").hide();

        frappe.msgprint({
            title: "RIASEC Assessment",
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

        $("#riasec-progress")
            .text(
                `Question ${current} of ${questions.length}`
            );

        $("#riasec-progress-percent")
            .text(
                `${percentage}%`
            );

        $("#riasec-progress-bar")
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
            $("#riasec-options");

        container.empty();

        options.forEach(function (option) {

            const checked =
                answers[question.name] === option.score
                    ? "checked"
                    : "";

            const html = `
                <label class="riasec-option"
                       data-score="${option.score}">

                    <input
                        type="radio"
                        name="riasec-answer"
                        value="${option.score}"
                        ${checked}
                    >

                    <div class="riasec-option-content">

                        <div class="riasec-option-score">
                            ${option.score}
                        </div>

                        <div class="riasec-option-label">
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
                "No RIASEC Assessment questions found."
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


        $("#riasec-domain")
            .text(
                question.domain || ""
            );


        $("#riasec-question")
            .text(
                question.question || ""
            );


        render_options(question);

        update_progress();


        $("#riasec-prev")
            .prop(
                "disabled",
                currentIndex === 0
            );


        if (
            currentIndex ===
            questions.length - 1
        ) {

            $("#riasec-next")
                .hide();

            $("#riasec-submit")
                .show();

        } else {

            $("#riasec-next")
                .show();

            $("#riasec-submit")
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
                "jcnp_management.api.save_riasec_answer",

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

        console.log("Starting RIASEC Assessment...");

        frappe.call({

            method:
                "jcnp_management.api.start_riasec_assessment",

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
                    "Unable to start the RIASEC Assessment."
                );

                return;
            }

            // ==========================================
            // ALREADY COMPLETED
            // ==========================================

            if (
                r.message.status === "Completed"
            ) {

                load_assessment();

                return;
            }

            // ==========================================
            // NEW / IN PROGRESS
            // ==========================================

            load_assessment();

        }).catch(function (error) {

            console.error(
                "Start assessment failed:",
                error
            );

            show_error(
                error.message ||
                "Unable to start the RIASEC Assessment."
            );

        });
    }

    // =========================================================
    // LOAD ASSESSMENT
    // =========================================================

    function load_assessment() {

        console.log(
            "Loading RIASEC Assessment..."
        );

        frappe.call({

            method:
                "jcnp_management.api.get_riasec_assessment",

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

            $("#riasec-loading")
                .hide();


            // Show app

            $("#riasec-app")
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
                "Unable to load RIASEC Assessment."
            );
        });
    }


    // =========================================================
    // ANSWER CLICK
    // =========================================================

    $(document).on(
        "click",
        "#riasec-options .riasec-option",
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

            $("#riasec-options .riasec-option")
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
        "#riasec-prev",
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
        "#riasec-next",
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
        "#riasec-submit",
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

                "Are you sure you want to submit your RIASEC Assessment?",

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
                "jcnp_management.api.submit_riasec_assessment",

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
        $("#riasec-loading").hide();
        $("#riasec-progress").text("Assessment Completed");
        const completed = format_date(result.completed_on);
        $("#riasec-completion-note")
            .text(`Completed${completed ? ` ${completed}` : ""} · ${result.count || (result.questions || []).length} of ${result.count || (result.questions || []).length} questions answered · scored on a 1–4 scale.`)
            .prop("hidden", false);

        const domains = [
            { name: "Realistic", average: result.realistic_average, percentage: result.realistic_percentage },
            { name: "Investigative", average: result.investigative_average, percentage: result.investigative_percentage },
            { name: "Artistic", average: result.artistic_average, percentage: result.artistic_percentage },
            { name: "Social", average: result.social_average, percentage: result.social_percentage },
            { name: "Enterprising", average: result.enterprising_average, percentage: result.enterprising_percentage },
            { name: "Conventional", average: result.conventional_average, percentage: result.conventional_percentage }
        ].map(function (item) {
            item.average = Number(item.average) || (Number(item.percentage) || 0) / 25;
            item.percentage = Number(item.percentage) || item.average * 25;
            return item;
        }).sort(function (a, b) { return b.average - a.average; });

        const holland = result.holland_code || domains.slice(0, 3).map(function (item) {
            return riasecMeta[item.name].code;
        }).join("");
        const topNames = [result.top_riasec_domain, result.second_riasec_domain, result.third_riasec_domain]
            .filter(Boolean);
        if (!topNames.length) domains.slice(0, 3).forEach(function (item) { topNames.push(item.name); });

        const hero = $("<section>", { class: "riasec-card" }).append(
            $("<div>", { class: "riasec-card-body code-hero" }).append(
                $("<div>", { class: "code-box" }).append(
                    $("<div>", { class: "code-value", text: holland || "—" }),
                    $("<div>", { class: "code-label", text: "Holland code" })
                ),
                $("<div>", { class: "code-copy" }).append(
                    $("<div>", { class: "code-title", text: topNames.join(" → ") || "Career interest profile" }),
                    $("<p>", { text: "Your three highest interests, in order. Most real careers combine two or three interest areas rather than relying on only one." })
                )
            )
        );

        const scoreBody = $("<div>", { class: "riasec-card-body" });
        domains.forEach(function (item, index) {
            const meta = riasecMeta[item.name];
            const band = item.average >= 3 ? "High" : item.average >= 2 ? "Moderate" : "Emerging";
            scoreBody.append($("<div>", { class: `score-row${index < 3 ? " top-score" : ""}` }).append(
                $("<div>", { class: "score-top" }).append(
                    $("<span>", { class: "score-name", text: item.name }),
                    $("<span>", { class: "score-code", text: `(${meta.code})` }),
                    $("<span>", { class: "score-band", text: band }),
                    $("<span>", { class: "score-value", text: `${item.average.toFixed(2)} / 4` })
                ),
                $("<div>", { class: "score-track" }).append(
                    $("<i>").css("width", `${Math.min(100, item.percentage)}%`)
                ),
                $("<div>", { class: "score-desc", text: meta.description })
            ));
        });
        const scores = $("<section>", { class: "riasec-card" }).append(
            $("<div>", { class: "riasec-card-head" }).append(
                $("<h3>", { text: "Your scores" }),
                $("<small>", { text: "highest first" })
            ),
            scoreBody
        );

        const tied = domains.filter(function (item) {
            return Math.abs(item.average - domains[0].average) < 0.005;
        });
        const tieNote = tied.length > 1
            ? $("<div>", { class: "riasec-note", text: `${tied.map(function (item) { return item.name; }).join(", ")} have the same score. Ties are normal; the order between tied interests is not meaningful on its own.` })
            : null;

        const tbody = $("<tbody>");
        (result.questions || []).forEach(function (question) {
            tbody.append($("<tr>").append(
                $("<td>", { text: question.question || "—" }),
                $("<td>", { text: question.domain || "—" }),
                $("<td>", { text: question.score == null ? "—" : String(question.score) })
            ));
        });
        const responsesCard = $("<section>", { class: "riasec-card" }).append(
            $("<div>", { class: "riasec-card-head" }).append(
                $("<h3>", { text: "Item responses" }),
                $("<small>", { text: `${(result.questions || []).length} answers` })
            ),
            $("<div>", { class: "riasec-card-body" }).append(
                $("<div>", { class: "riasec-table-wrap" }).append(
                    $("<table>", { class: "riasec-table" }).append(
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
        const back = $("<a>", { class: "riasec-btn riasec-back", href: "/student-dashboard", text: "← Back to dashboard" });
        const app = $("#riasec-app").empty().append(hero, scores);
        if (tieNote) app.append(tieNote);
        app.append(responsesCard, back).show();
    }
    function show_result(result) {

        $("#riasec-app")
            .hide();

        $("#riasec-progress")
            .text(
                "Assessment Completed"
            );

        $("#riasec-progress-percent")
            .text("100%");

        $("#riasec-progress-bar")
            .css(
                "width",
                "100%"
            );

        frappe.msgprint({
            title:
                "Assessment Completed",

            message:
                "Your RIASEC Assessment has been submitted successfully.",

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
