const guides = {

    bleeding: {
        title: "Cuts and Bleeding",
        warning: "Seek urgent medical help if bleeding is severe or does not stop with firm pressure.",
        steps: [
            "Wash your hands and use gloves if available.",
            "Apply firm pressure using a clean cloth or dressing.",
            "Once bleeding is controlled, rinse a minor wound with clean water.",
            "Cover the wound with a sterile dressing.",
            "Monitor for redness, swelling or infection."
        ]
    },

    burns: {
        title: "Burns",
        warning: "Serious, deep, chemical or electrical burns require urgent medical attention.",
        steps: [
            "Move away from the heat source if safe.",
            "Cool the burn under cool or lukewarm running water for 20 minutes.",
            "Remove jewellery near the burn if it is not stuck.",
            "Cover loosely with a sterile dressing.",
            "Seek medical advice for serious burns."
        ]
    },

    cpr: {
        title: "CPR (Cardiopulmonary Resuscitation)",
        warning: "Call emergency services immediately if someone is unresponsive and not breathing normally.",
        steps: [
            "Check that the area is safe.",
            "Check responsiveness and normal breathing.",
            "Call emergency services and request an AED.",
            "Start chest compressions if trained.",
            "Use an AED as soon as available and follow its instructions."
        ]
    },

    choking: {
        title: "Choking",
        warning: "Severe choking is life-threatening. Call emergency services immediately.",
        steps: [
            "Encourage the person to cough if they can cough effectively.",
            "If coughing is ineffective, give up to five back blows.",
            "If the blockage remains, call emergency services.",
            "Follow age-appropriate choking first aid guidance.",
            "If the person becomes unresponsive, start CPR if trained."
        ]
    },

    fever: {
        title: "Fever",
        warning: "Seek urgent medical help for difficulty breathing, confusion, seizures or other severe symptoms.",
        steps: [
            "Check the person's temperature using a thermometer.",
            "Encourage regular fluids.",
            "Allow the person to rest.",
            "Keep them comfortably dressed.",
            "Seek medical advice if symptoms persist or worsen."
        ]
    },

    seizure: {
        title: "Seizures",
        warning: "Call emergency services if a seizure lasts five minutes or longer, repeats, or the person has difficulty breathing.",
        steps: [
            "Protect the person from nearby dangerous objects.",
            "Place something soft under their head.",
            "Do not restrain their movements.",
            "Do not put anything inside their mouth.",
            "When movements stop, check breathing and place them in the recovery position if appropriate."
        ]
    }
};


// DISPLAY GUIDE DETAILS

function showGuide(topic) {

    const guide = guides[topic];

    if (!guide) return;

    document.getElementById("guideTitle").textContent =
        guide.title;

    document.getElementById("guideWarning").textContent =
        guide.warning;

    const steps = document.getElementById("guideSteps");

    steps.innerHTML = "";

    guide.steps.forEach(step => {

        const li = document.createElement("li");

        li.textContent = step;

        steps.appendChild(li);

    });

    document.getElementById("instructions").hidden = false;

    document.getElementById("instructions").scrollIntoView({
        behavior: "smooth"
    });

}


// CLOSE GUIDE

function closeGuide() {

    document.getElementById("instructions").hidden = true;

    document.getElementById("guides").scrollIntoView({
        behavior: "smooth"
    });

}


// SEARCH TOPICS

function searchTopics() {

    const input = document
        .getElementById("searchInput")
        .value.toLowerCase()
        .trim();

    const cards = document.querySelectorAll(".guide-card");

    cards.forEach(card => {

        const text = card.innerText.toLowerCase();

        card.style.display = text.includes(input) ? "block" : "none";

    });

}


// FILTER CATEGORIES

function filterCategory(category) {

    const cards = document.querySelectorAll(".guide-card");

    cards.forEach(card => {

        const cardCategory = card.dataset.category;

        card.style.display =
            category === "all" || cardCategory === category
            ? "block"
            : "none";

    });

    document.getElementById("guides").scrollIntoView({
        behavior: "smooth"
    });

}

// BUTTON EVENT LISTENERS

document.addEventListener("DOMContentLoaded", function () {

    document.querySelectorAll("[data-topic]").forEach(button => {
        button.addEventListener("click", function () {
            showGuide(this.dataset.topic);
        });
    });

    document.querySelectorAll("[data-filter]").forEach(button => {
        button.addEventListener("click", function () {
            filterCategory(this.dataset.filter);
        });
    });

    document.getElementById("backButton").addEventListener("click", closeGuide);

    document.getElementById("searchButton").addEventListener("click", searchTopics);

    document.getElementById("searchInput").addEventListener("input", searchTopics);

});