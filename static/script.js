document.addEventListener("DOMContentLoaded", function () {
    const picInput = document.getElementById("pic-input");
    if (picInput) {
        picInput.addEventListener("change", function () {
            const file = picInput.files[0];
            if (!file) return;

            const reader = new FileReader();
            reader.onload = function (e) {
                let img = document.getElementById("pic-preview");
                if (!img) {
                    const placeholder = document.getElementById("pic-preview-icon");
                    img = document.createElement("img");
                    img.id = "pic-preview";
                    img.className = "profile-pic-preview";
                    placeholder.replaceWith(img);
                }
                img.src = e.target.result;
            };
            reader.readAsDataURL(file);
        });
    }
    const thread = document.getElementById("message-thread");
    if (thread) {
        const otherId = thread.dataset.otherId;
        let lastTimestamp = thread.dataset.lastTimestamp;

        thread.scrollTop = thread.scrollHeight;
        function buildBubble(message) {
            const bubble = document.createElement("div");
            bubble.className = "message-bubble " + (message.mine ? "mine" : "theirs");

            const textNode = document.createTextNode(message.body);
            bubble.appendChild(textNode);

            const timeSpan = document.createElement("span");
            timeSpan.className = "message-time";
            timeSpan.textContent = message.created_at;
            bubble.appendChild(timeSpan);

            return bubble;
        }
        function poll() {
            fetch(`/messages/${otherId}/poll?since=${encodeURIComponent(lastTimestamp)}`)
                .then((response) => response.json())
                .then((newMessages) => {
                    if (newMessages.length === 0) return;

                    newMessages.forEach((message) => {
                        thread.appendChild(buildBubble(message));
                        lastTimestamp = message.created_at;
                    });

                    thread.scrollTop = thread.scrollHeight;
                });
        }

        setInterval(poll, 3000);
    }
});
