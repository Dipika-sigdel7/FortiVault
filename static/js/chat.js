document.addEventListener("DOMContentLoaded", () => {

    const userList = document.getElementById("user-list");
    const messagesContainer =
        document.getElementById("messages-container");

    const messageForm =
        document.getElementById("message-form");

    const messageInput =
        document.getElementById("message-input");

    const sendButton =
        document.getElementById("send-button");

    const chatUsername =
        document.getElementById("chat-username");

    const chatStatus =
        document.getElementById("chat-status");

    let selectedUserId = null;


    // =========================================================
    // LOAD FORTIVAULT USERS
    // =========================================================

    async function loadUsers() {

        try {

            const response = await fetch("/chat/users", {
                method: "GET",
                credentials: "same-origin"
            });

            const data = await response.json();

            console.log("CHAT USERS RESPONSE:", data);

            if (!response.ok) {

                throw new Error(
                    data.error || "Unable to load users."
                );
            }

            userList.innerHTML = "";

            if (!Array.isArray(data) || data.length === 0) {

                userList.innerHTML = `
                    <div class="loading-users">
                        No other FortiVault users found.
                    </div>
                `;

                return;
            }


            data.forEach(user => {

                const userButton =
                    document.createElement("button");

                userButton.type = "button";

                userButton.className = "chat-user";

                userButton.innerHTML = `
                    <div class="user-avatar">
                        🔐
                    </div>

                    <div class="user-details">

                        <strong>
                            ${escapeHTML(user.username)}
                        </strong>

                        <span>
                            FortiVault User
                        </span>

                    </div>
                `;


                userButton.addEventListener(
                    "click",
                    () => selectUser(user)
                );


                userList.appendChild(userButton);

            });

        }

        catch (error) {

            console.error(
                "CHAT USERS ERROR:",
                error
            );

            userList.innerHTML = `
                <div class="loading-users">
                    Unable to load FortiVault users.
                    <br><br>
                    <small>
                        ${escapeHTML(error.message)}
                    </small>
                </div>
            `;
        }
    }


    // =========================================================
    // SELECT USER
    // =========================================================

    function selectUser(user) {

        selectedUserId = user.id;

        chatUsername.textContent = user.username;

        chatStatus.textContent =
            "Secure communication";

        messageInput.disabled = false;

        sendButton.disabled = false;

        loadMessages(user.id);
    }


    // =========================================================
    // LOAD MESSAGES
    // =========================================================

    async function loadMessages(userId) {

        try {

            const response =
                await fetch(`/chat/messages/${userId}`, {
                    credentials: "same-origin"
                });

            const messages =
                await response.json();

            if (!response.ok) {

                throw new Error(
                    messages.error ||
                    "Unable to load messages."
                );
            }

            messagesContainer.innerHTML = "";


            if (messages.length === 0) {

                messagesContainer.innerHTML = `
                    <div class="chat-placeholder">

                        <div class="chat-icon">
                            🔐
                        </div>

                        <h1>
                            Start Secure Conversation
                        </h1>

                        <p>
                            No messages yet.
                            Send a secure message.
                        </p>

                        <div class="security-badge">
                            ENCRYPTED CHAT
                        </div>

                    </div>
                `;

                return;
            }


            messages.forEach(message => {

                const messageElement =
                    document.createElement("div");

                const isMine =
                    Number(message.sender_id) !==
                    Number(selectedUserId);

                messageElement.className =
                    isMine
                        ? "message message-sent"
                        : "message message-received";


                messageElement.innerHTML = `

                    <div class="message-content">

                        <p>
                            ${escapeHTML(
                                message.encrypted_message
                            )}
                        </p>

                        <small>
                            ${formatTime(message.sent_at)}
                        </small>

                    </div>

                `;


                messagesContainer.appendChild(
                    messageElement
                );

            });


            messagesContainer.scrollTop =
                messagesContainer.scrollHeight;

        }

        catch (error) {

            console.error(
                "MESSAGE ERROR:",
                error
            );

        }
    }


    // =========================================================
    // SEND MESSAGE
    // =========================================================

    messageForm.addEventListener(
        "submit",
        async (event) => {

            event.preventDefault();

            if (!selectedUserId) {

                alert(
                    "Please select a FortiVault user first."
                );

                return;
            }


            const message =
                messageInput.value.trim();


            if (!message) {
                return;
            }


            sendButton.disabled = true;


            try {

                const response =
                    await fetch("/chat/send", {

                        method: "POST",

                        headers: {
                            "Content-Type":
                                "application/json"
                        },

                        credentials:
                            "same-origin",

                        body: JSON.stringify({

                            receiver_id:
                                selectedUserId,

                            message:
                                message

                        })

                    });


                const data =
                    await response.json();


                if (!response.ok) {

                    throw new Error(
                        data.error ||
                        "Message could not be sent."
                    );
                }


                messageInput.value = "";

                await loadMessages(
                    selectedUserId
                );

            }

            catch (error) {

                console.error(
                    "SEND MESSAGE ERROR:",
                    error
                );

                alert(error.message);

            }

            finally {

                sendButton.disabled = false;

                messageInput.focus();
            }

        }
    );


    // =========================================================
    // ESCAPE HTML
    // =========================================================

    function escapeHTML(value) {

        const div =
            document.createElement("div");

        div.textContent =
            value ?? "";

        return div.innerHTML;
    }


    // =========================================================
    // FORMAT TIME
    // =========================================================

    function formatTime(timestamp) {

        if (!timestamp) {
            return "";
        }

        const date =
            new Date(timestamp);

        if (Number.isNaN(date.getTime())) {
            return "";
        }

        return date.toLocaleString();
    }


    // =========================================================
    // START
    // =========================================================

    loadUsers();

});