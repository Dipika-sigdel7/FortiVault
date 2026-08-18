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

    const chatAvatar =
        document.getElementById("chat-avatar");


    let selectedUserId = null;


    // =====================================================
    // LOAD FORTIVAULT USERS
    // =====================================================

    async function loadUsers() {

        try {

            const response = await fetch("/chat/users");

            if (!response.ok) {

                throw new Error(
                    "Unable to load users."
                );
            }

            const users = await response.json();

            userList.innerHTML = "";


            if (users.length === 0) {

                userList.innerHTML = `
                    <div class="loading-users">
                        No other FortiVault users found.
                    </div>
                `;

                return;
            }


            users.forEach(user => {

                const userElement =
                    document.createElement("button");

                userElement.className = "chat-user";

                userElement.type = "button";

                userElement.innerHTML = `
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


                userElement.addEventListener(
                    "click",
                    () => {

                        selectUser(
                            user.id,
                            user.username
                        );

                    }
                );


                userList.appendChild(userElement);

            });


        } catch (error) {

            console.error(
                "Chat user loading error:",
                error
            );

            userList.innerHTML = `
                <div class="loading-users">
                    Unable to load FortiVault users.
                </div>
            `;

        }

    }


    // =====================================================
    // SELECT USER
    // =====================================================

    function selectUser(userId, username) {

        selectedUserId = userId;


        chatUsername.textContent = username;

        chatStatus.textContent =
            "Secure communication";

        chatAvatar.textContent = "🔐";


        messageInput.disabled = false;

        sendButton.disabled = false;

        messageInput.focus();


        loadMessages(userId);


        document
            .querySelectorAll(".chat-user")
            .forEach(user => {

                user.classList.remove("active");

            });


        const users =
            document.querySelectorAll(".chat-user");

        users.forEach(user => {

            if (
                user.textContent
                    .toLowerCase()
                    .includes(username.toLowerCase())
            ) {

                user.classList.add("active");

            }

        });

    }


    // =====================================================
    // LOAD MESSAGES
    // =====================================================

    async function loadMessages(userId) {

        try {

            const response =
                await fetch(
                    `/chat/messages/${userId}`
                );


            if (!response.ok) {

                throw new Error(
                    "Unable to load messages."
                );

            }


            const messages =
                await response.json();


            messagesContainer.innerHTML = "";


            if (messages.length === 0) {

                messagesContainer.innerHTML = `
                    <div class="chat-placeholder">

                        <div class="chat-icon">
                            🔐
                        </div>

                        <h1>
                            Start a Secure Conversation
                        </h1>

                        <p>
                            No messages yet.
                            Send your first encrypted message.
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
                        ? "message sent"
                        : "message received";


                messageElement.innerHTML = `

                    <div class="message-content">

                        <p>
                            ${escapeHTML(
                                message.encrypted_message
                            )}
                        </p>

                        <small>
                            ${formatTime(
                                message.sent_at
                            )}
                        </small>

                    </div>

                `;


                messagesContainer.appendChild(
                    messageElement
                );

            });


            messagesContainer.scrollTop =
                messagesContainer.scrollHeight;


        } catch (error) {

            console.error(
                "Message loading error:",
                error
            );

        }

    }


    // =====================================================
    // SEND MESSAGE
    // =====================================================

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
                    await fetch(
                        "/chat/send",
                        {
                            method: "POST",

                            headers: {
                                "Content-Type":
                                    "application/json"
                            },

                            body: JSON.stringify({

                                receiver_id:
                                    selectedUserId,

                                message:
                                    message

                            })

                        }
                    );


                const result =
                    await response.json();


                if (!response.ok) {

                    throw new Error(
                        result.error ||
                        "Message could not be sent."
                    );

                }


                messageInput.value = "";


                await loadMessages(
                    selectedUserId
                );


            } catch (error) {

                console.error(
                    "Send message error:",
                    error
                );

                alert(error.message);


            } finally {

                sendButton.disabled = false;

                messageInput.focus();

            }

        }
    );


    // =====================================================
    // HTML ESCAPE
    // =====================================================

    function escapeHTML(value) {

        const div =
            document.createElement("div");

        div.textContent = value;

        return div.innerHTML;

    }


    // =====================================================
    // FORMAT TIME
    // =====================================================

    function formatTime(timestamp) {

        if (!timestamp) {

            return "";

        }

        const date =
            new Date(timestamp);

        if (isNaN(date.getTime())) {

            return "";

        }

        return date.toLocaleTimeString(
            [],
            {
                hour: "2-digit",
                minute: "2-digit"
            }
        );

    }


    // =====================================================
    // START CHAT
    // =====================================================

    loadUsers();

});