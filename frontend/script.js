const API_URL = "http://localhost:8001";
             let chatHistory = [];
             let allProducts = [];
             let cart = { items: [], total: 0, item_count: 0 };
             let authToken = localStorage.getItem("auth_token") || null;
             let currentUser = JSON.parse(
                 localStorage.getItem("current_user") || "null",
             );

             // Theme toggle function
             function toggleTheme() {
                 const html = document.documentElement;
                 const currentTheme = html.getAttribute("data-theme");
                 const newTheme = currentTheme === "dark" ? "light" : "dark";
                 html.setAttribute("data-theme", newTheme);
                 localStorage.setItem("theme", newTheme);
                 lucide.createIcons();
             }

             function initTheme() {
                 const savedTheme = localStorage.getItem("theme");
                 if (savedTheme) {
                     document.documentElement.setAttribute("data-theme", savedTheme);
                 } else if (window.matchMedia("(prefers-color-scheme: dark)").matches) {
                     document.documentElement.setAttribute("data-theme", "dark");
                 }
                 lucide.createIcons();
             }

             // Toast notification function
            function showToast(
                message,
                type = "success",
                duration = 3000,
                actionButton = null,
            ) {
                const toastContainer =
                    document.getElementById("toast-container");
                if (!toastContainer) return;

                const toast = document.createElement("div");
                toast.className = `toast ${type}`;

                const iconMap = {
                    success: "check-circle",
                    error: "x-circle",
                    info: "info",
                };

                const iconName = iconMap[type] || "info";

                const actionButtonHtml = actionButton
                    ? `
          <div style="margin-top: 0.5rem; padding-top: 0.5rem; border-top: 1px solid hsl(var(--border));">
            ${actionButton}
          </div>
        `
                    : "";

                toast.innerHTML = `
          <div style="flex: 1; display: flex; flex-direction: column;">
            <div style="display: flex; align-items: center; gap: 0.75rem;">
              <i data-lucide="${iconName}" class="w-5 h-5 flex-shrink-0"></i>
              <span class="flex-1">${message}</span>
              <button
                onclick="this.closest('.toast').classList.add('hiding'); setTimeout(() => this.closest('.toast').remove(), 300)"
                class="text-gray-400 hover:text-gray-600 flex-shrink-0"
              >
                <i data-lucide="x" class="w-4 h-4"></i>
              </button>
            </div>
            ${actionButtonHtml}
          </div>
        `;

                toastContainer.appendChild(toast);
                lucide.createIcons();

                // Auto remove after duration (longer if there's an action button)
                const autoRemoveDuration = actionButton
                    ? duration * 2
                    : duration;
                setTimeout(() => {
                    toast.classList.add("hiding");
                    setTimeout(() => {
                        if (toast.parentNode) {
                            toast.remove();
                        }
                    }, 300);
                }, autoRemoveDuration);
            }

            // Show "View Orders" button after successful checkout
            function showViewOrdersButton(orderId) {
                const toastContainer =
                    document.getElementById("toast-container");
                if (!toastContainer) return;

                // Find the last success toast
                const existingToasts =
                    toastContainer.querySelectorAll(".toast.success");
                if (existingToasts.length > 0) {
                    const lastToast = existingToasts[existingToasts.length - 1];
                    const contentDiv = lastToast.querySelector(
                        'div[style*="flex: 1"]',
                    );

                    // Check if button already exists
                    if (
                        contentDiv &&
                        !contentDiv.querySelector(
                            'button[onclick*="viewOrderHistory"]',
                        )
                    ) {
                        const actionDiv = document.createElement("div");
                        actionDiv.style.cssText =
                            "margin-top: 0.5rem; padding-top: 0.5rem; border-top: 1px solid hsl(var(--border));";

                        const button = document.createElement("button");
                        button.style.cssText = `
              padding: 0.5rem 1rem;
              border: none;
              border-radius: 0.375rem;
              background: hsl(var(--primary));
              color: hsl(var(--primary-foreground));
              cursor: pointer;
              font-weight: 500;
              font-size: 0.875rem;
              transition: all 0.2s;
              display: inline-flex;
              align-items: center;
              gap: 0.5rem;
              width: 100%;
              justify-content: center;
            `;
                        button.onmouseover = () =>
                            (button.style.opacity = "0.9");
                        button.onmouseout = () => (button.style.opacity = "1");
                        button.onclick = () => {
                            viewOrderHistory();
                            lastToast.classList.add("hiding");
                            setTimeout(() => lastToast.remove(), 300);
                        };
                        button.innerHTML =
                            '<i data-lucide="package" style="width: 16px; height: 16px;"></i> View Orders';

                        actionDiv.appendChild(button);
                        contentDiv.appendChild(actionDiv);
                        lucide.createIcons();

                        // Extend the toast duration since there's an action button
                        clearTimeout(lastToast._timeout);
                        lastToast._timeout = setTimeout(() => {
                            lastToast.classList.add("hiding");
                            setTimeout(() => {
                                if (lastToast.parentNode) {
                                    lastToast.remove();
                                }
                            }, 300);
                        }, 6000); // 6 seconds instead of 3
                    }
                }
            }

// Initialize
             document.addEventListener("DOMContentLoaded", function () {
                 // Initialize Lucide icons
                 lucide.createIcons();

                 // Initialize theme
                 initTheme();

                 // Check authentication
                 checkAuth();

                 loadProducts();
                 loadCart();
                 loadChatHistory();
             });

            // Auth functions
            function checkAuth() {
                // Refresh from localStorage
                authToken = localStorage.getItem("auth_token") || null;
                currentUser = JSON.parse(
                    localStorage.getItem("current_user") || "null",
                );
                if (isAuthenticated()) {
                    updateUIForLoggedIn();
                } else {
                    updateUIForLoggedOut();
                }
            }

            function updateUIForLoggedIn() {
                document.getElementById("user-info").style.display = "flex";
                document.getElementById("user-email").textContent =
                    currentUser.email;
                document.getElementById("chat-btn").style.display = "flex";
                document.getElementById("login-btn").style.display = "none";
                document.getElementById("login-to-chat-btn").style.display =
                    "none";
                document.getElementById("chat-placeholder-text").textContent =
                    "Start chatting...";
                document.getElementById("cart-icon").style.display = "flex";
                lucide.createIcons();
                // Enable chat input
                const chatInput = document.getElementById("chat-input");
                if (chatInput) {
                    chatInput.disabled = false;
                    chatInput.placeholder = "Ask me to find products...";
                }
                lucide.createIcons();
            }

            function updateUIForLoggedOut() {
                document.getElementById("user-info").style.display = "none";
                document.getElementById("chat-btn").style.display = "none";
                document.getElementById("login-btn").style.display = "flex";
                document.getElementById("login-to-chat-btn").style.display =
                    "block";
                document.getElementById("chat-placeholder-text").textContent =
                    "Please login to chat";
                document.getElementById("cart-icon").style.display = "none";
                lucide.createIcons();
                // Disable chat input
                const chatInput = document.getElementById("chat-input");
                if (chatInput) {
                    chatInput.disabled = true;
                    chatInput.placeholder = "Please login to chat...";
                }
                // Close sidebar if open
                const sidebar = document.getElementById("sidebar");
                if (sidebar && sidebar.classList.contains("open")) {
                    toggleSidebar();
                }
                lucide.createIcons();
            }

            function showAuthModal() {
                document
                    .getElementById("auth-modal")
                    .classList.remove("hidden");
                document.getElementById("auth-modal").classList.add("flex");
                showLoginForm();
                // Reset password visibility when opening modal
                const loginPassword = document.getElementById("login-password");
                const registerPassword =
                    document.getElementById("register-password");
                if (loginPassword) {
                    loginPassword.type = "password";
                    const loginToggle = document.getElementById(
                        "login-password-toggle",
                    );
                    if (loginToggle) {
                        const loginIcon =
                            loginToggle.querySelector("i[data-lucide]");
                        if (loginIcon) {
                            loginIcon.setAttribute("data-lucide", "eye");
                        }
                    }
                }
                if (registerPassword) {
                    registerPassword.type = "password";
                    const registerToggle = document.getElementById(
                        "register-password-toggle",
                    );
                    if (registerToggle) {
                        const registerIcon =
                            registerToggle.querySelector("i[data-lucide]");
                        if (registerIcon) {
                            registerIcon.setAttribute("data-lucide", "eye");
                        }
                    }
                }
                lucide.createIcons();
            }

            function closeAuthModal() {
                document.getElementById("auth-modal").classList.add("hidden");
                document.getElementById("auth-modal").classList.remove("flex");
                document.getElementById("auth-error").style.display = "none";
            }

            function showLoginForm() {
                document.getElementById("login-form").style.display = "block";
                document.getElementById("register-form").style.display = "none";
                document.getElementById("auth-modal-title").textContent =
                    "Login";
                document.getElementById("auth-error").style.display = "none";
                // Reset password visibility when switching forms
                const loginPassword = document.getElementById("login-password");
                if (loginPassword) {
                    loginPassword.type = "password";
                    const loginToggle = document.getElementById(
                        "login-password-toggle",
                    );
                    if (loginToggle) {
                        const loginIcon =
                            loginToggle.querySelector("i[data-lucide]");
                        if (loginIcon) {
                            loginIcon.setAttribute("data-lucide", "eye");
                        }
                    }
                }
                lucide.createIcons();
            }

            function showRegisterForm() {
                document.getElementById("login-form").style.display = "none";
                document.getElementById("register-form").style.display =
                    "block";
                document.getElementById("auth-modal-title").textContent =
                    "Register";
                document.getElementById("auth-error").style.display = "none";
                // Reset password visibility when switching forms
                const registerPassword =
                    document.getElementById("register-password");
                if (registerPassword) {
                    registerPassword.type = "password";
                    const registerToggle = document.getElementById(
                        "register-password-toggle",
                    );
                    if (registerToggle) {
                        const registerIcon =
                            registerToggle.querySelector("i[data-lucide]");
                        if (registerIcon) {
                            registerIcon.setAttribute("data-lucide", "eye");
                        }
                    }
                }
                lucide.createIcons();
            }

            function togglePasswordVisibility(inputId, toggleButtonId) {
                const passwordInput = document.getElementById(inputId);
                const toggleButton = document.getElementById(toggleButtonId);

                if (!passwordInput || !toggleButton) {
                    return;
                }

                const icon = toggleButton.querySelector("i[data-lucide]");

                if (!icon) {
                    return;
                }

                if (passwordInput.type === "password") {
                    passwordInput.type = "text";
                    icon.setAttribute("data-lucide", "eye-off");
                } else {
                    passwordInput.type = "password";
                    icon.setAttribute("data-lucide", "eye");
                }
                lucide.createIcons();
            }

            async function handleLogin(event) {
                event.preventDefault();
                const email = document.getElementById("login-email").value;
                const password =
                    document.getElementById("login-password").value;
                const errorDiv = document.getElementById("auth-error");

                try {
                    const response = await fetch(`${API_URL}/auth/login`, {
                        method: "POST",
                        headers: {
                            "Content-Type": "application/json",
                        },
                        body: JSON.stringify({ email, password }),
                    });

                    if (response.ok) {
                        const data = await response.json();
                        authToken = data.access_token;
                        currentUser = { id: data.user_id, email: data.email };

                        localStorage.setItem("auth_token", authToken);
                        localStorage.setItem(
                            "current_user",
                            JSON.stringify(currentUser),
                        );

                        closeAuthModal();
                        updateUIForLoggedIn();
                        loadCart(); // Reload cart for user
                        showToast("Login successful! Welcome back.", "success");
                    } else {
                        const error = await response.json();
                        errorDiv.textContent = error.detail || "Login failed";
                        errorDiv.style.display = "block";
                    }
                } catch (error) {
                    errorDiv.textContent = "Error connecting to server";
                    errorDiv.style.display = "block";
                }
            }

            async function handleRegister(event) {
                event.preventDefault();
                const email = document.getElementById("register-email").value;
                const password =
                    document.getElementById("register-password").value;
                const errorDiv = document.getElementById("auth-error");

                try {
                    const response = await fetch(`${API_URL}/auth/register`, {
                        method: "POST",
                        headers: {
                            "Content-Type": "application/json",
                        },
                        body: JSON.stringify({ email, password }),
                    });

                    if (response.ok) {
                        const data = await response.json();
                        authToken = data.access_token;
                        currentUser = { id: data.user_id, email: data.email };

                        localStorage.setItem("auth_token", authToken);
                        localStorage.setItem(
                            "current_user",
                            JSON.stringify(currentUser),
                        );

                        closeAuthModal();
                        updateUIForLoggedIn();
                    } else {
                        const error = await response.json();
                        errorDiv.textContent =
                            error.detail || "Registration failed";
                        errorDiv.style.display = "block";
                    }
                } catch (error) {
                    errorDiv.textContent = "Error connecting to server";
                    errorDiv.style.display = "block";
                }
            }

            async function logout() {
                const confirmed = await showLogoutConfirmation();
                if (!confirmed) {
                    return; // User cancelled logout
                }

                authToken = null;
                currentUser = null;
                localStorage.removeItem("auth_token");
                localStorage.removeItem("current_user");
                updateUIForLoggedOut();
                loadCart(); // Clear cart display
                showToast("Logged out successfully.", "success");
            }

            function showLogoutConfirmation() {
                return new Promise((resolve) => {
                    // Create modal overlay
                    const overlay = document.createElement("div");
                    overlay.style.cssText = `
            position: fixed;
            top: 0;
            left: 0;
            right: 0;
            bottom: 0;
            background: rgba(0, 0, 0, 0.5);
            display: flex;
            align-items: center;
            justify-content: center;
            z-index: 10000;
            backdrop-filter: blur(4px);
          `;

                    // Create modal dialog
                    const modal = document.createElement("div");
                    modal.style.cssText = `
            background: hsl(var(--background));
            border-radius: 0.5rem;
            padding: 1.5rem;
            max-width: 400px;
            width: 90%;
            box-shadow: 0 10px 25px rgba(0, 0, 0, 0.2);
            border: 1px solid hsl(var(--border));
          `;

                    modal.innerHTML = `
            <div style="margin-bottom: 1rem;">
              <h3 style="font-size: 1.25rem; font-weight: 600; margin-bottom: 0.5rem; color: hsl(var(--foreground)); display: flex; align-items: center; gap: 0.5rem;">
                <i data-lucide="log-out" class="w-5 h-5"></i>
                Confirm Logout
              </h3>
              <p style="color: hsl(var(--muted-foreground));">
                Are you sure you want to logout? You will need to login again to access your account.
              </p>
            </div>
            <div style="display: flex; gap: 0.75rem; justify-content: flex-end;">
              <button id="logout-cancel-btn" style="
                padding: 0.5rem 1rem;
                border: 1px solid hsl(var(--border));
                border-radius: 0.375rem;
                background: hsl(var(--background));
                color: hsl(var(--foreground));
                cursor: pointer;
                font-weight: 500;
                transition: all 0.2s;
              " onmouseover="this.style.backgroundColor='hsl(var(--muted))'"
                 onmouseout="this.style.backgroundColor='hsl(var(--background))'">
                Cancel
              </button>
              <button id="logout-confirm-btn" style="
                padding: 0.5rem 1rem;
                border: none;
                border-radius: 0.375rem;
                background: hsl(var(--destructive));
                color: hsl(var(--destructive-foreground));
                cursor: pointer;
                font-weight: 500;
                transition: all 0.2s;
              " onmouseover="this.style.opacity='0.9'"
                 onmouseout="this.style.opacity='1'">
                Yes, Logout
              </button>
            </div>
          `;

                    overlay.appendChild(modal);
                    document.body.appendChild(overlay);

                    // Initialize icons
                    lucide.createIcons();

                    // Handle button clicks
                    const confirmBtn = modal.querySelector(
                        "#logout-confirm-btn",
                    );
                    const cancelBtn = modal.querySelector("#logout-cancel-btn");

                    const cleanup = () => {
                        document.body.removeChild(overlay);
                    };

                    confirmBtn.addEventListener("click", () => {
                        cleanup();
                        resolve(true);
                    });

                    cancelBtn.addEventListener("click", () => {
                        cleanup();
                        resolve(false);
                    });

                    // Close on overlay click
                    overlay.addEventListener("click", (e) => {
                        if (e.target === overlay) {
                            cleanup();
                            resolve(false);
                        }
                    });

                    // Close on Escape key
                    const handleEscape = (e) => {
                        if (e.key === "Escape") {
                            cleanup();
                            resolve(false);
                            document.removeEventListener(
                                "keydown",
                                handleEscape,
                            );
                        }
                    };
                    document.addEventListener("keydown", handleEscape);
                });
            }

            function getAuthHeaders() {
                // Always get fresh token from localStorage
                const token = localStorage.getItem("auth_token");
                if (!token) {
                    return {};
                }
                return {
                    Authorization: `Bearer ${token}`,
                };
            }

            function isAuthenticated() {
                // Check both localStorage and variable
                const token = localStorage.getItem("auth_token");
                const user = localStorage.getItem("current_user");
                return token && user && token !== "null" && user !== "null";
            }

            // Sidebar toggle
            function toggleSidebar() {
                // Check if user is logged in (refresh from localStorage)
                authToken = localStorage.getItem("auth_token") || null;
                currentUser = JSON.parse(
                    localStorage.getItem("current_user") || "null",
                );
                if (!isAuthenticated()) {
                    showAuthModal();
                    return;
                }

                const sidebar = document.getElementById("sidebar");
                const overlay = document.getElementById("overlay");
                const mainContent = document.getElementById("main-content");
                const checkoutPage = document.getElementById("checkout-page");

                sidebar.classList.toggle("open");
                overlay.classList.toggle("active");

                // Adjust main content and checkout page
                if (sidebar.classList.contains("open")) {
                    mainContent.style.marginRight = "400px";
                    if (checkoutPage) checkoutPage.style.marginRight = "400px";
                } else {
                    mainContent.style.marginRight = "0";
                    if (checkoutPage) checkoutPage.style.marginRight = "0";
                }
            }

            // Chat functions
            async function handleChatSubmit(event) {
                event.preventDefault();

                // Check authentication first (refresh from localStorage)
                authToken = localStorage.getItem("auth_token") || null;
                currentUser = JSON.parse(
                    localStorage.getItem("current_user") || "null",
                );
                if (!isAuthenticated()) {
                    showAuthModal();
                    return;
                }

                const input = document.getElementById("chat-input");
                const sendBtn = document.getElementById("send-btn");
                const command = input.value.trim();

                if (!command) return;

                // Check if this is a checkout command (HITL - Human In The Loop)
                const checkoutKeywords = [
                    "checkout",
                    "place order",
                    "complete order",
                    "buy now",
                    "purchase",
                    "order now",
                    "proceed to checkout",
                ];
                const isCheckoutCommand = checkoutKeywords.some((keyword) =>
                    command.toLowerCase().includes(keyword.toLowerCase()),
                );

                if (isCheckoutCommand) {
                    // Show confirmation dialog
                    const confirmed = await showCheckoutConfirmation();
                    if (!confirmed) {
                        // User cancelled, add a message and re-enable input
                        addChatMessage(
                            "Checkout cancelled by user.",
                            "assistant",
                            false,
                        );
                        input.disabled = false;
                        sendBtn.disabled = false;
                        sendBtn.textContent = "Send";
                        input.focus();
                        return;
                    }
                }

                // Disable input
                input.disabled = true;
                sendBtn.disabled = true;
                sendBtn.textContent = "Processing";

                // Add user message
                addChatMessage(command, "user");
                input.value = "";

                // Create a placeholder message for the assistant response that we'll update
                let assistantMessageId = null;
                let assistantMessageContent = "";
                let finalResult = null;

                try {
                    // Use fetch with streaming for Server-Sent Events
                    const authHeaders = getAuthHeaders();
                    const response = await fetch(
                        `${API_URL}/process-command-stream?command=${encodeURIComponent(
                            command,
                        )}`,
                        {
                            method: "POST",
                            headers: {
                                Accept: "text/event-stream",
                                ...authHeaders,
                            },
                        },
                    );

                    if (response.status === 401) {
                        logout();
                        addChatMessage(
                            "Session expired. Please login again.",
                            "assistant",
                            false,
                        );
                        showAuthModal();
                        return;
                    }

                    if (!response.ok) {
                        throw new Error("API request failed");
                    }

                    // Read the stream
                    const reader = response.body.getReader();
                    const decoder = new TextDecoder();
                    let buffer = "";
                    // Accumulate status messages to show full sequence (outside loop to persist)
                    let statusMessages = [];

                    while (true) {
                        const { done, value } = await reader.read();
                        if (done) break;

                        buffer += decoder.decode(value, { stream: true });
                        const lines = buffer.split("\n\n");
                        buffer = lines.pop() || ""; // Keep incomplete line in buffer

                        for (const line of lines) {
                            if (line.startsWith("data: ")) {
                                try {
                                    const data = JSON.parse(line.slice(6));

                                    if (data.type === "status") {
                                        // Clean message (remove emojis for cleaner display)
                                        const cleanMsg = (
                                            data.message || "Processing..."
                                        )
                                            .replace(
                                                /[🔄🔧📊🛒✅🤖💭✨🔍⚙️✓❌]/g,
                                                "",
                                            )
                                            .trim();
                                        // Mark previous status as completed if there's a new one
                                        if (
                                            statusMessages.length > 0 &&
                                            statusMessages[
                                                statusMessages.length - 1
                                            ].active
                                        ) {
                                            statusMessages[
                                                statusMessages.length - 1
                                            ].active = false;
                                            statusMessages[
                                                statusMessages.length - 1
                                            ].completed = true;
                                        }
                                        statusMessages.push({
                                            type: "status",
                                            message: cleanMsg,
                                            active: true,
                                        });
                                        if (!assistantMessageId) {
                                            assistantMessageId = addChatMessage(
                                                "",
                                                "assistant",
                                                true,
                                                true,
                                            );
                                        }
                                        updateStatusDisplay(
                                            assistantMessageId,
                                            statusMessages,
                                        );
                                    } else if (data.type === "tool_call") {
                                        // Show tool call
                                        const toolName = data.tool || "unknown";
                                        const toolArgs = data.args || {};
                                        // Mark previous status as completed
                                        if (statusMessages.length > 0) {
                                            statusMessages[
                                                statusMessages.length - 1
                                            ].active = false;
                                            statusMessages[
                                                statusMessages.length - 1
                                            ].completed = true;
                                        }
                                        statusMessages.push({
                                            type: "tool_call",
                                            tool: toolName,
                                            args: toolArgs,
                                            active: true,
                                        });
                                        updateStatusDisplay(
                                            assistantMessageId,
                                            statusMessages,
                                        );
                                    } else if (data.type === "tool_result") {
                                        // Mark tool call as completed
                                        if (statusMessages.length > 0) {
                                            statusMessages[
                                                statusMessages.length - 1
                                            ].active = false;
                                            statusMessages[
                                                statusMessages.length - 1
                                            ].completed = true;
                                        }
                                        updateStatusDisplay(
                                            assistantMessageId,
                                            statusMessages,
                                        );
                                    } else if (data.type === "result") {
                                        // Final result
                                        finalResult = data;
                                        const graphResult = data.result || {};
                                        let message =
                                            data.message ||
                                            graphResult.message ||
                                            "No response";
                                        const success =
                                            graphResult.success !== false;

                                        // Show detailed error if available
                                        if (!success && data.error) {
                                            message = `**Error:** ${data.error}\n\n${message}`;
                                            if (data.error_type) {
                                                message = `**Error Type:** ${data.error_type}\n\n${message}`;
                                            }
                                        }

                                        let responseText = message;
                                        let cartItemsHtml = "";
                                        let actionButtonHtml = "";

                                        // Check for action status and add appropriate button
                                        // Note: assistantMessageId is defined in the outer scope
                                        if (
                                            graphResult.status ===
                                                "UPDATED_CART" &&
                                            assistantMessageId
                                        ) {
                                            actionButtonHtml = `
                        <div style="margin-top: 1rem;">
                          <button id="view-cart-btn-${assistantMessageId}"
                                  onclick="viewCartFromButton()"
                                  style="
                                    padding: 0.5rem 1rem;
                                    border: none;
                                    border-radius: 0.375rem;
                                    background: hsl(var(--primary));
                                    color: hsl(var(--primary-foreground));
                                    cursor: pointer;
                                    font-weight: 500;
                                    transition: all 0.2s;
                                    display: inline-flex;
                                    align-items: center;
                                    gap: 0.5rem;
                                  "
                                  onmouseover="this.style.opacity='0.9'"
                                  onmouseout="this.style.opacity='1'">
                            <i data-lucide="shopping-cart" style="width: 16px; height: 16px;"></i>
                            View Cart
                           </button>
                         </div>
                       `;
                                         if (success === true) {
                                             loadCart();
                                         }
                                         }

                                        if (
                                            graphResult.products &&
                                            graphResult.products.length > 0
                                        ) {
                                            const productsList =
                                                graphResult.products
                                                    .map(
                                                        (p) =>
                                                            `- **${p.name}** - $${p.price.toFixed(2)}`,
                                                    )
                                                    .join("\n");
                                            responseText += `\n\n**Found Products:**\n${productsList}`;
                                        } else if (graphResult.product) {
                                            // Handle single product details
                                            const p = graphResult.product;
                                            responseText += `\n\n**Product Details:**\n`;
                                            responseText += `- **Name:** ${p.name}\n`;
                                            if (p.description) {
                                                responseText += `- **Description:** ${p.description}\n`;
                                            }
                                            responseText += `- **Price:** $${p.price.toFixed(2)}\n`;
                                            responseText += `- **Stock:** ${p.stock} available\n`;
                                            if (p.category) {
                                                responseText += `- **Category:** ${p.category}\n`;
                                            }
                                        } else if (
                                            graphResult.cart_items &&
                                            graphResult.cart_items.length > 0
                                        ) {
                                            // Handle cart items with collapsible section
                                            const cartItems =
                                                graphResult.cart_items;
                                            const cartItemsList = cartItems
                                                .map(
                                                    (item) =>
                                                        `- **${item.name}** (Qty: ${
                                                            item.quantity
                                                        }) - $${item.price.toFixed(
                                                            2,
                                                        )} each = $${item.subtotal.toFixed(2)}`,
                                                )
                                                .join("\n");

                                            // Create collapsible HTML for cart items
                                            cartItemsHtml = `
                        <details class="cart-items-details" style="margin-top: 0.75rem;">
                          <summary style="cursor: pointer; font-weight: 500; color: hsl(var(--primary)); padding: 0.5rem; border-radius: 0.25rem; user-select: none; transition: background-color 0.2s;"
                                   onmouseover="this.style.backgroundColor='hsl(var(--muted))'"
                                   onmouseout="this.style.backgroundColor='transparent'">
                            <span style="display: inline-flex; align-items: center; gap: 0.5rem;">

                              View items (${cartItems.length} item${
                                  cartItems.length !== 1 ? "s" : ""
                              })
                            </span>
                          </summary>
                          <div style="margin-top: 0.5rem; padding-left: 1.5rem; padding-top: 0.5rem; border-left: 2px solid hsl(var(--border));">
                            ${marked.parse(cartItemsList)}
                          </div>
                        </details>
                      `;
                                        }

                                        // Mark all status messages as completed
                                        statusMessages.forEach((msg) => {
                                            msg.active = false;
                                            msg.completed = true;
                                        });

                                        // Mark all status messages as completed
                                        statusMessages.forEach((msg) => {
                                            msg.active = false;
                                            msg.completed = true;
                                        });

                                        // Combine status log with final result
                                        if (statusMessages.length > 0) {
                                            const statusHtml =
                                                formatStatusLog(statusMessages);
                                            const messageDiv =
                                                document.getElementById(
                                                    assistantMessageId,
                                                );
                                            if (messageDiv) {
                                                const roleLabel =
                                                    "<strong>Assistant:</strong>";
                                                const responseSection =
                                                    marked.parse(
                                                        `\n\n**Response:**\n${responseText}`,
                                                    );
                                                // Add cart items HTML and action button if present
                                                let fullResponse = cartItemsHtml
                                                    ? `<div>${responseSection}</div>${cartItemsHtml}`
                                                    : `<div>${responseSection}</div>`;
                                                if (actionButtonHtml) {
                                                    fullResponse +=
                                                        actionButtonHtml;
                                                }
                                                messageDiv.innerHTML = `<p>${roleLabel}</p>${statusHtml}<hr style="margin: 1rem 0; border: none; border-top: 1px solid hsl(var(--border));">${fullResponse}`;
                                                messageDiv.classList.remove(
                                                    "chat-message-streaming",
                                                );
                                                if (success === true) {
                                                    messageDiv.classList.add(
                                                        "chat-message-success",
                                                    );
                                                    messageDiv.classList.remove(
                                                        "chat-message-warning",
                                                    );
                                                } else if (success === false) {
                                                    messageDiv.classList.add(
                                                        "chat-message-warning",
                                                    );
                                                    messageDiv.classList.remove(
                                                        "chat-message-success",
                                                    );
                                                }
                                                const chatHistory =
                                                    document.getElementById(
                                                        "chat-history",
                                                    );
                                                chatHistory.scrollTop =
                                                    chatHistory.scrollHeight;
                                                lucide.createIcons();

                                                // Setup status log collapsible chevron rotation
                                                setTimeout(() => {
                                                    const statusDetails =
                                                        messageDiv.querySelector(
                                                            "details.status-log-details",
                                                        );
                                                    if (statusDetails) {
                                                        const chevron =
                                                            statusDetails.querySelector(
                                                                "i.status-chevron",
                                                            );
                                                        if (chevron) {
                                                            statusDetails.addEventListener(
                                                                "toggle",
                                                                () => {
                                                                    if (
                                                                        statusDetails.open
                                                                    ) {
                                                                        chevron.style.transform =
                                                                            "rotate(90deg)";
                                                                    } else {
                                                                        chevron.style.transform =
                                                                            "rotate(0deg)";
                                                                    }
                                                                },
                                                            );
                                                            lucide.createIcons();
                                                        }
                                                    }
                                                }, 50);

                                                // Setup cart items collapsible after icons are created
                                                if (cartItemsHtml) {
                                                    setTimeout(() => {
                                                        const details =
                                                            messageDiv.querySelector(
                                                                "details.cart-items-details",
                                                            );
                                                        if (details) {
                                                            const chevron =
                                                                details.querySelector(
                                                                    'i[data-lucide="chevron-right"]',
                                                                );
                                                            if (chevron) {
                                                                details.addEventListener(
                                                                    "toggle",
                                                                    () => {
                                                                        if (
                                                                            details.open
                                                                        ) {
                                                                            chevron.style.transform =
                                                                                "rotate(90deg)";
                                                                        } else {
                                                                            chevron.style.transform =
                                                                                "rotate(0deg)";
                                                                        }
                                                                    },
                                                                );
                                                                lucide.createIcons();
                                                            }
                                                        }
                                                    }, 50);
                                                }
                                            }
                                            assistantMessageContent =
                                                statusHtml +
                                                "\n\n---\n\n**Response:**\n" +
                                                responseText;
                                        } else {
                                            // Handle case without status messages
                                            const messageDiv =
                                                document.getElementById(
                                                    assistantMessageId,
                                                );
                                            if (messageDiv) {
                                                const responseSection =
                                                    marked.parse(responseText);
                                                let fullResponse = cartItemsHtml
                                                    ? `<div>${responseSection}</div>${cartItemsHtml}`
                                                    : `<div>${responseSection}</div>`;
                                                if (actionButtonHtml) {
                                                    fullResponse +=
                                                        actionButtonHtml;
                                                }
                                                messageDiv.innerHTML =
                                                    fullResponse;
                                                messageDiv.classList.remove(
                                                    "chat-message-streaming",
                                                );
                                                if (success === true) {
                                                    messageDiv.classList.add(
                                                        "chat-message-success",
                                                    );
                                                    messageDiv.classList.remove(
                                                        "chat-message-warning",
                                                    );
                                                } else if (success === false) {
                                                    messageDiv.classList.add(
                                                        "chat-message-warning",
                                                    );
                                                    messageDiv.classList.remove(
                                                        "chat-message-success",
                                                    );
                                                }
                                                lucide.createIcons();

                                                // Setup cart items collapsible
                                                if (cartItemsHtml) {
                                                    setTimeout(() => {
                                                        const details =
                                                            messageDiv.querySelector(
                                                                "details.cart-items-details",
                                                            );
                                                        if (details) {
                                                            const chevron =
                                                                details.querySelector(
                                                                    'i[data-lucide="chevron-right"]',
                                                                );
                                                            if (chevron) {
                                                                details.addEventListener(
                                                                    "toggle",
                                                                    () => {
                                                                        if (
                                                                            details.open
                                                                        ) {
                                                                            chevron.style.transform =
                                                                                "rotate(90deg)";
                                                                        } else {
                                                                            chevron.style.transform =
                                                                                "rotate(0deg)";
                                                                        }
                                                                    },
                                                                );
                                                                lucide.createIcons();
                                                            }
                                                        }
                                                    }, 50);
                                                }

                                                // Initialize icons for action button
                                                if (actionButtonHtml) {
                                                    setTimeout(() => {
                                                        lucide.createIcons();
                                                    }, 50);
                                                }
                                            }
                                            assistantMessageContent =
                                                responseText;
                                        }
                                    } else if (data.type === "error") {
                                        // Error occurred
                                        const errorMsg =
                                            data.message ||
                                            data.error ||
                                            "An error occurred";
                                        updateChatMessage(
                                            assistantMessageId,
                                            `❌ ${errorMsg}`,
                                            false,
                                        );
                                        assistantMessageContent = errorMsg;
                                    }
                                } catch (e) {
                                    console.error(
                                        "Error parsing SSE data:",
                                        e,
                                        line,
                                    );
                                }
                            }
                        }
                    }

                    // Re-initialize icons after adding message
                    lucide.createIcons();

                    // Save to localStorage
                    chatHistory.push({ role: "user", content: command });
                    if (assistantMessageContent) {
                        chatHistory.push({
                            role: "assistant",
                            content: assistantMessageContent,
                            success: finalResult?.success !== false,
                        });
                        saveChatHistory();
                    }

                    const chatResult = finalResult?.result || {};
                    if (chatResult.status === "UPDATED_CART" || chatResult.order_placed) {
                        loadCart();
                    }
                } catch (error) {
                    console.error("Error:", error);
                    if (assistantMessageId) {
                        updateChatMessage(
                            assistantMessageId,
                            "❌ Failed to process command. Please try again.",
                            false,
                        );
                    } else {
                        addChatMessage(
                            "Failed to process command. Please try again.",
                            "assistant",
                            false,
                        );
                    }
                } finally {
                    input.disabled = false;
                    sendBtn.disabled = false;
                    sendBtn.textContent = "Send";
                    input.focus();
                }
            }

            function addChatMessage(
                content,
                role,
                success = null,
                isStreaming = false,
            ) {
                const chatHistory = document.getElementById("chat-history");
                const placeholder = document.getElementById("chat-placeholder");

                if (placeholder) {
                    placeholder.style.display = "none";
                }

                const messageDiv = document.createElement("div");
                messageDiv.className = "chat-message";
                // Generate unique ID for the message
                const messageId = `msg-${Date.now()}-${Math.random()
                    .toString(36)
                    .substr(2, 9)}`;
                messageDiv.id = messageId;

                if (role === "assistant") {
                    if (success === true) {
                        messageDiv.classList.add("chat-message-success");
                    } else if (success === false) {
                        messageDiv.classList.add("chat-message-warning");
                    }
                    if (isStreaming) {
                        messageDiv.classList.add("chat-message-streaming");
                    }
                }

                const roleLabel =
                    role === "user" ? "**You:**" : "**Assistant:**";
                const fullContent = `${roleLabel} ${content}`;

                // Render markdown to HTML
                const renderedMarkdown = marked.parse(fullContent);
                messageDiv.innerHTML = renderedMarkdown;

                chatHistory.appendChild(messageDiv);
                chatHistory.scrollTop = chatHistory.scrollHeight;

                // Re-initialize icons for new content
                lucide.createIcons();

                return messageId;
            }

            function formatStatusLog(statusMessages) {
                if (statusMessages.length === 0) {
                    return "";
                }

                let statusItemsHtml = "";
                statusMessages.forEach((msg) => {
                    const classes = ["status-log-item"];
                    if (msg.active) classes.push("active");
                    if (msg.completed) classes.push("completed");

                    let displayText = msg.message || "";
                    if (msg.type === "tool_call") {
                        const argsStr =
                            Object.keys(msg.args || {}).length > 0
                                ? `(${Object.keys(msg.args)
                                      .map(
                                          (k) =>
                                              `${k}=${JSON.stringify(msg.args[k])}`,
                                      )
                                      .join(", ")})`
                                : "()";
                        displayText = `Calling tool: ${msg.tool}${argsStr}`;
                    }

                    statusItemsHtml += `<div class="${classes.join(
                        " ",
                    )}">${displayText}</div>`;
                });

                // Wrap in collapsible details element (collapsed by default)
                const html = `
          <details class="status-log-details" style="margin-top: 0.5rem;">
            <summary style="cursor: pointer; font-weight: 500; color: hsl(var(--primary)); padding: 0.5rem; border-radius: 0.25rem; user-select: none; transition: background-color 0.2s; display: flex; align-items: center; gap: 0.5rem;"
                     onmouseover="this.style.backgroundColor='hsl(var(--muted))'"
                     onmouseout="this.style.backgroundColor='transparent'">
              <i data-lucide="chevron-right" class="status-chevron" style="width: 16px; height: 16px; transition: transform 0.2s;"></i>
              <span>Agent Status (${statusMessages.length} step${
                  statusMessages.length !== 1 ? "s" : ""
              })</span>
            </summary>
            <div class="status-log" style="margin-top: 0.5rem; padding-left: 0.5rem;">
              ${statusItemsHtml}
            </div>
          </details>
        `;
                return html;
            }

            function updateStatusDisplay(messageId, statusMessages) {
                if (!messageId) return;

                const messageDiv = document.getElementById(messageId);
                if (!messageDiv) {
                    console.warn(`Message with ID ${messageId} not found`);
                    return;
                }

                const statusHtml = formatStatusLog(statusMessages);
                const roleLabel = "<strong>Assistant:</strong>";

                // Directly set HTML (status log is already HTML)
                messageDiv.innerHTML = `<p>${roleLabel}</p>${statusHtml}`;

                // Scroll to bottom
                const chatHistory = document.getElementById("chat-history");
                chatHistory.scrollTop = chatHistory.scrollHeight;

                // Re-initialize icons
                lucide.createIcons();

                // Setup status log collapsible chevron rotation
                setTimeout(() => {
                    const statusDetails = messageDiv.querySelector(
                        "details.status-log-details",
                    );
                    if (statusDetails) {
                        const chevron =
                            statusDetails.querySelector("i.status-chevron");
                        if (chevron) {
                            statusDetails.addEventListener("toggle", () => {
                                if (statusDetails.open) {
                                    chevron.style.transform = "rotate(90deg)";
                                } else {
                                    chevron.style.transform = "rotate(0deg)";
                                }
                            });
                            lucide.createIcons();
                        }
                    }
                }, 50);
            }

            // HITL: Show checkout confirmation dialog
            function showCheckoutConfirmation() {
                return new Promise((resolve) => {
                    // Create modal overlay
                    const overlay = document.createElement("div");
                    overlay.style.cssText = `
            position: fixed;
            top: 0;
            left: 0;
            right: 0;
            bottom: 0;
            background: rgba(0, 0, 0, 0.5);
            display: flex;
            align-items: center;
            justify-content: center;
            z-index: 10000;
            backdrop-filter: blur(4px);
          `;

                    // Create modal dialog
                    const modal = document.createElement("div");
                    modal.style.cssText = `
            background: hsl(var(--background));
            border-radius: 0.5rem;
            padding: 1.5rem;
            max-width: 500px;
            width: 90%;
            box-shadow: 0 10px 25px rgba(0, 0, 0, 0.2);
            border: 1px solid hsl(var(--border));
          `;

                    modal.innerHTML = `
            <div style="margin-bottom: 1rem;">
              <h3 style="font-size: 1.25rem; font-weight: 600; margin-bottom: 0.5rem; color: hsl(var(--foreground));">
                Confirm Order Placement
              </h3>
              <p style="color: hsl(var(--muted-foreground)); margin-bottom: 1rem;">
                Are you sure you want to place this order? This action will:
              </p>
              <ul style="list-style: disc; padding-left: 1.5rem; margin-bottom: 1rem; color: hsl(var(--muted-foreground));">
                <li>Create and place your order</li>
                <li>Update product inventory</li>
                <li>Clear your cart</li>
              </ul>
            </div>
            <div style="display: flex; gap: 0.75rem; justify-content: flex-end;">
              <button id="checkout-cancel-btn" style="
                padding: 0.5rem 1rem;
                border: 1px solid hsl(var(--border));
                border-radius: 0.375rem;
                background: hsl(var(--background));
                color: hsl(var(--foreground));
                cursor: pointer;
                font-weight: 500;
                transition: all 0.2s;
              " onmouseover="this.style.backgroundColor='hsl(var(--muted))'"
                 onmouseout="this.style.backgroundColor='hsl(var(--background))'">
                Cancel
              </button>
              <button id="checkout-confirm-btn" style="
                padding: 0.5rem 1rem;
                border: none;
                border-radius: 0.375rem;
                background: hsl(var(--primary));
                color: hsl(var(--primary-foreground));
                cursor: pointer;
                font-weight: 500;
                transition: all 0.2s;
              " onmouseover="this.style.opacity='0.9'"
                 onmouseout="this.style.opacity='1'">
                Yes, Place Order
              </button>
            </div>
          `;

                    overlay.appendChild(modal);
                    document.body.appendChild(overlay);

                    // Handle button clicks
                    const confirmBtn = modal.querySelector(
                        "#checkout-confirm-btn",
                    );
                    const cancelBtn = modal.querySelector(
                        "#checkout-cancel-btn",
                    );

                    const cleanup = () => {
                        document.body.removeChild(overlay);
                    };

                    confirmBtn.addEventListener("click", () => {
                        cleanup();
                        resolve(true);
                    });

                    cancelBtn.addEventListener("click", () => {
                        cleanup();
                        resolve(false);
                    });

                    // Close on overlay click
                    overlay.addEventListener("click", (e) => {
                        if (e.target === overlay) {
                            cleanup();
                            resolve(false);
                        }
                    });

                    // Close on Escape key
                    const handleEscape = (e) => {
                        if (e.key === "Escape") {
                            cleanup();
                            resolve(false);
                            document.removeEventListener(
                                "keydown",
                                handleEscape,
                            );
                        }
                    };
                    document.addEventListener("keydown", handleEscape);
                });
            }

            // Function to handle "View Cart" button click
            async function viewCartFromButton() {
                const chatInput = document.getElementById("chat-input");
                if (chatInput) {
                    chatInput.value = "view cart";
                    chatInput.focus();
                    // Create a synthetic event and call handleChatSubmit
                    const syntheticEvent = {
                        preventDefault: () => {},
                    };
                    await handleChatSubmit(syntheticEvent);
                }
            }

            function updateChatMessage(messageId, content, success = null) {
                const messageDiv = document.getElementById(messageId);
                if (!messageDiv) {
                    console.warn(`Message with ID ${messageId} not found`);
                    return;
                }

                // Update classes
                messageDiv.classList.remove("chat-message-streaming");
                if (success === true) {
                    messageDiv.classList.add("chat-message-success");
                    messageDiv.classList.remove("chat-message-warning");
                } else if (success === false) {
                    messageDiv.classList.add("chat-message-warning");
                    messageDiv.classList.remove("chat-message-success");
                }

                const roleLabel = "**Assistant:**";
                const fullContent = `${roleLabel} ${content}`;

                // Render markdown to HTML
                const renderedMarkdown = marked.parse(fullContent);
                messageDiv.innerHTML = renderedMarkdown;

                // Scroll to bottom
                const chatHistory = document.getElementById("chat-history");
                chatHistory.scrollTop = chatHistory.scrollHeight;

                // Re-initialize icons
                lucide.createIcons();
            }

            async function clearChat() {
                if (
                    !confirm(
                        "Are you sure you want to clear the chat history? This will also delete your chat history from the server.",
                    )
                ) {
                    return;
                }

                // Check authentication
                authToken = localStorage.getItem("auth_token") || null;
                currentUser = JSON.parse(
                    localStorage.getItem("current_user") || "null",
                );
                if (!isAuthenticated()) {
                    alert("Please login to clear chat history");
                    return;
                }

                try {
                    // Clear from database
                    const response = await fetch(`${API_URL}/chat/history`, {
                        method: "DELETE",
                        headers: {
                            Accept: "application/json",
                            ...getAuthHeaders(),
                        },
                    });

                    if (response.ok) {
                        // Clear from localStorage
                        chatHistory = [];
                        saveChatHistory();

                        // Clear UI
                        const chatHistoryEl =
                            document.getElementById("chat-history");
                        chatHistoryEl.innerHTML =
                            '<div class="text-center text-gray-500 py-8 text-sm flex flex-col items-center gap-2" id="chat-placeholder"><i data-lucide="message-circle" class="w-8 h-8 text-gray-400"></i><span>Start chatting...</span></div>';
                        lucide.createIcons();
                    } else if (response.status === 401) {
                        logout();
                        alert("Session expired. Please login again.");
                    } else {
                        const error = await response.json();
                        alert(error.detail || "Failed to clear chat history");
                    }
                } catch (error) {
                    console.error("Error clearing chat history:", error);
                    alert(
                        "Error connecting to server. Chat history cleared locally only.",
                    );
                    // Still clear locally even if server call fails
                    chatHistory = [];
                    saveChatHistory();
                    const chatHistoryEl =
                        document.getElementById("chat-history");
                    chatHistoryEl.innerHTML =
                        '<div class="text-center text-gray-500 py-8 text-sm flex flex-col items-center gap-2" id="chat-placeholder"><i data-lucide="message-circle" class="w-8 h-8 text-gray-400"></i><span>Start chatting...</span></div>';
                    lucide.createIcons();
                }
            }

            function loadChatHistory() {
                const stored = localStorage.getItem("chat_history");
                if (stored) {
                    try {
                        chatHistory = JSON.parse(stored);
                        const chatHistoryEl =
                            document.getElementById("chat-history");
                        const placeholder =
                            document.getElementById("chat-placeholder");

                        if (chatHistory.length > 0) {
                            if (placeholder) placeholder.style.display = "none";
                            chatHistory.forEach((msg) => {
                                addChatMessage(
                                    msg.content,
                                    msg.role,
                                    msg.success,
                                );
                            });
                            // Icons are already initialized by addChatMessage, but ensure they're all created
                            lucide.createIcons();
                        }
                    } catch (e) {
                        console.error("Error loading chat history:", e);
                    }
                }
            }

            function saveChatHistory() {
                localStorage.setItem(
                    "chat_history",
                    JSON.stringify(chatHistory),
                );
            }

            // Product functions
            async function loadProducts() {
                const loading = document.getElementById("loading");
                const container = document.getElementById("products-container");

                loading.style.display = "block";
                container.innerHTML = "";

                try {
                    const response = await fetch(`${API_URL}/products`);
                    if (response.ok) {
                        allProducts = await response.json();
                        displayProducts(allProducts);
                    }
                } catch (error) {
                    console.error("Error loading products:", error);
                } finally {
                    loading.style.display = "none";
                }
            }

            function handleSearch() {
                const searchQuery = document
                    .getElementById("search-input")
                    .value.toLowerCase();
                const categoryFilter =
                    document.getElementById("category-filter").value;

                let filtered = allProducts;

                if (searchQuery) {
                    filtered = filtered.filter(
                        (p) =>
                            p.name.toLowerCase().includes(searchQuery) ||
                            p.description
                                ?.toLowerCase()
                                .includes(searchQuery) ||
                            p.category?.toLowerCase().includes(searchQuery),
                    );
                }

                if (categoryFilter !== "All") {
                    filtered = filtered.filter(
                        (p) => p.category === categoryFilter,
                    );
                }

                displayProducts(filtered);
            }

            function displayProducts(products) {
                const container = document.getElementById("products-container");
                const noProducts = document.getElementById("no-products");

                if (products.length === 0) {
                    container.innerHTML = "";
                    noProducts.style.display = "block";
                    return;
                }

                noProducts.style.display = "none";
                container.innerHTML = products
                    .map(
                        (product) => `
                <div class="card">
                    ${
                        product.image_url
                            ? `
                    <div class="mb-4 rounded-lg overflow-hidden bg-gray-100" style="aspect-ratio: 4/3;">
                        <img
                            src="${product.image_url}"
                            alt="${product.name}"
                            class="w-full h-full object-cover"
                            onerror="this.src='https://via.placeholder.com/400x300?text=${encodeURIComponent(
                                product.name,
                            )}'"
                        />
                    </div>
                    `
                            : ""
                    }
                    <h3 class="text-lg font-semibold mb-2">${product.name}</h3>
                    <p class="text-2xl font-bold text-green-600 mb-2">$${product.price.toFixed(
                        2,
                    )}</p>
                    <span class="badge ${
                        product.stock > 0
                            ? "badge-success"
                            : "badge-destructive"
                    } flex items-center gap-1">
                        ${
                            product.stock > 0
                                ? '<i data-lucide="check-circle" class="w-3 h-3"></i> In Stock'
                                : '<i data-lucide="x-circle" class="w-3 h-3"></i> Out of Stock'
                        }
                    </span>
                    <p class="text-sm text-gray-600 mt-2">${(
                        product.description || ""
                    ).substring(0, 80)}...</p>
                    ${
                        product.stock > 0
                            ? `
                        <div class="flex gap-2 mt-4">
                            <input type="number" min="1" max="${Math.min(
                                product.stock,
                                10,
                            )}" value="1"
                                   class="input w-20" id="qty-${product.id}">
                            <button class="btn btn-primary flex-1 flex items-center justify-center gap-2" onclick="addToCart(${
                                product.id
                            }, ${product.id})">
                                <i data-lucide="shopping-cart" class="w-4 h-4"></i>
                                Add to Cart
                            </button>
                        </div>
                    `
                            : `
                        <button class="btn btn-secondary w-full mt-4 flex items-center justify-center gap-2" disabled>
                          <i data-lucide="x-circle" class="w-4 h-4"></i>
                          Out of Stock
                        </button>
                    `
                    }
                </div>
            `,
                    )
                    .join("");
                lucide.createIcons();
            }

            // Cart functions
            async function addToCart(productId, inputId) {
                if (!authToken) {
                    showAuthModal();
                    return;
                }

                const qtyInput = document.getElementById(`qty-${inputId}`);
                const quantity = parseInt(qtyInput?.value || 1);

                try {
                    const response = await fetch(`${API_URL}/cart/add`, {
                        method: "POST",
                        headers: {
                            "Content-Type": "application/json",
                            ...getAuthHeaders(),
                        },
                        body: JSON.stringify({
                            product_id: productId,
                            quantity,
                        }),
                    });

                    if (response.ok) {
                        loadCart();
                        showToast(
                            `Added ${quantity} item(s) to cart!`,
                            "success",
                        );
                    } else if (response.status === 401) {
                        logout();
                        showAuthModal();
                    } else {
                        const error = await response.json();
                        showToast(
                            error.detail || "Failed to add to cart",
                            "error",
                        );
                    }
                } catch (error) {
                    console.error("Error adding to cart:", error);
                    showToast(
                        "Error adding to cart. Please try again.",
                        "error",
                    );
                }
            }

            async function loadCart() {
                if (!authToken) {
                    cart = { items: [], total: 0, item_count: 0 };
                    updateCartUI();
                    return;
                }

                try {
                    const response = await fetch(`${API_URL}/cart/summary`, {
                        headers: getAuthHeaders(),
                    });
                    if (response.ok) {
                        cart = await response.json();
                        updateCartUI();
                    } else if (response.status === 401) {
                        // Token expired or invalid
                        logout();
                    }
                } catch (error) {
                    console.error("Error loading cart:", error);
                }
            }

            function updateCartUI() {
                const badge = document.getElementById("cart-badge");
                if (cart.item_count > 0) {
                    badge.textContent = cart.item_count;
                    badge.style.display = "flex";
                } else {
                    badge.style.display = "none";
                }

                const cartItems = document.getElementById("cart-items");
                const cartTotal = document.getElementById("cart-total");

                const cartActions = document.getElementById("cart-actions");

                if (cart.items && cart.items.length > 0) {
                    cartItems.innerHTML = cart.items
                        .map(
                            (item) => `
                    <div class="flex justify-between items-center py-2 border-b">
                        <div>
                            <p class="font-medium">${item.name}</p>
                            <p class="text-sm text-gray-600">$${item.price.toFixed(
                                2,
                            )} × ${item.quantity}</p>
                        </div>
                        <button class="text-red-500 hover:text-red-700" onclick="removeFromCart(${
                            item.id
                        })">
                          <i data-lucide="trash-2" class="w-4 h-4"></i>
                        </button>
                    </div>
                `,
                        )
                        .join("");
                    cartTotal.textContent = `$${cart.total.toFixed(2)}`;
                    if (cartActions) {
                        cartActions.style.display = "block";
                    }
                } else {
                    cartItems.innerHTML =
                        '<div class="text-gray-500 text-center py-4 flex flex-col items-center gap-2"><i data-lucide="shopping-cart" class="w-8 h-8 text-gray-400"></i><p>Your cart is empty</p></div>';
                    cartTotal.textContent = "$0.00";
                    if (cartActions) {
                        cartActions.style.display = "none";
                    }
                }

                // Re-initialize icons after rendering cart
                lucide.createIcons();
            }

            function toggleCart() {
                if (!authToken) {
                    showAuthModal();
                    return;
                }

                const modal = document.getElementById("cart-modal");
                modal.classList.toggle("hidden");
                modal.classList.toggle("flex");
                if (!modal.classList.contains("hidden")) {
                    loadCart();
                }
            }

            async function removeFromCart(cartItemId) {
                try {
                    const response = await fetch(
                        `${API_URL}/cart/item/${cartItemId}`,
                        {
                            method: "DELETE",
                            headers: getAuthHeaders(),
                        },
                    );

                    if (response.ok) {
                        loadCart();
                    } else if (response.status === 401) {
                        logout();
                    }
                } catch (error) {
                    console.error("Error removing from cart:", error);
                }
            }

            async function clearCart() {
                if (confirm("Are you sure you want to clear the cart?")) {
                    try {
                        const response = await fetch(`${API_URL}/cart`, {
                            method: "DELETE",
                            headers: getAuthHeaders(),
                        });

                        if (response.ok) {
                            loadCart();
                            toggleCart();
                        } else if (response.status === 401) {
                            logout();
                        }
                    } catch (error) {
                        console.error("Error clearing cart:", error);
                    }
                }
            }

            // Checkout functions
            function goToCheckout() {
                if (!authToken) {
                    showAuthModal();
                    return;
                }

                const mainContent = document.getElementById("main-content");
                const checkoutPage = document.getElementById("checkout-page");
                const sidebar = document.getElementById("sidebar");

                mainContent.style.display = "none";
                checkoutPage.style.display = "block";

                // Adjust checkout page margin if sidebar is open
                if (sidebar && sidebar.classList.contains("open")) {
                    checkoutPage.style.marginRight = "400px";
                }

                loadCheckoutPage();
                lucide.createIcons();
            }

            function goBackToProducts() {
                const mainContent = document.getElementById("main-content");
                const checkoutPage = document.getElementById("checkout-page");
                const sidebar = document.getElementById("sidebar");

                checkoutPage.style.display = "none";
                mainContent.style.display = "block";

                // Adjust main content margin if sidebar is open
                if (sidebar && sidebar.classList.contains("open")) {
                    mainContent.style.marginRight = "400px";
                }
            }

            function loadCheckoutPage() {
                const checkoutItems = document.getElementById("checkout-items");
                const checkoutTotal = document.getElementById(
                    "checkout-total-amount",
                );

                if (cart.items && cart.items.length > 0) {
                    checkoutItems.innerHTML = cart.items
                        .map(
                            (item) => `
            <div class="flex justify-between items-center py-3 border-b">
              <div>
                <p class="font-medium">${item.name}</p>
                <p class="text-sm text-gray-600">$${item.price.toFixed(2)} × ${
                    item.quantity
                }</p>
              </div>
              <p class="font-semibold">$${item.subtotal.toFixed(2)}</p>
            </div>
          `,
                        )
                        .join("");
                    checkoutTotal.textContent = `$${cart.total.toFixed(2)}`;
                } else {
                    checkoutItems.innerHTML =
                        '<p class="text-gray-500">No items in cart</p>';
                    checkoutTotal.textContent = "$0.00";
                }

                lucide.createIcons();
            }

            async function handleCartCheckout() {
                if (!authToken) {
                    showAuthModal();
                    return;
                }

                if (!cart.items || cart.items.length === 0) {
                    showToast("Your cart is empty", "error");
                    return;
                }

                // Show confirmation dialog
                const confirmed = await showCheckoutConfirmation();
                if (!confirmed) {
                    return; // User cancelled
                }

                // Close cart modal
                const modal = document.getElementById("cart-modal");
                if (modal) {
                    modal.classList.add("hidden");
                    modal.classList.remove("flex");
                }

                // Place order directly
                try {
                    const response = await fetch(`${API_URL}/checkout`, {
                        method: "POST",
                        headers: {
                            "Content-Type": "application/json",
                            ...getAuthHeaders(),
                        },
                    });

                    if (response.ok) {
                        const result = await response.json();
                        showToast(
                            `Order placed successfully! Order ID: ${result.order_id}`,
                            "success",
                        );
                        loadCart();

                        // Show "View Orders" button if order was successful
                        if (result.status === "ORDER_SUCCESS") {
                            showViewOrdersButton(result.order_id);
                        }
                    } else if (response.status === 401) {
                        logout();
                        showAuthModal();
                    } else {
                        const error = await response.json();
                        showToast(error.detail || "Checkout failed", "error");
                    }
                } catch (error) {
                    console.error("Error during checkout:", error);
                    showToast(
                        "Error during checkout. Please try again.",
                        "error",
                    );
                }
            }

            async function completeCheckout() {
                if (!authToken) {
                    showAuthModal();
                    return;
                }

                if (!cart.items || cart.items.length === 0) {
                    alert("Your cart is empty");
                    return;
                }

                try {
                    const response = await fetch(`${API_URL}/checkout`, {
                        method: "POST",
                        headers: {
                            "Content-Type": "application/json",
                            ...getAuthHeaders(),
                        },
                    });

                    if (response.ok) {
                        const result = await response.json();
                        showToast(
                            `Order placed successfully! Order ID: ${result.order_id}`,
                            "success",
                        );
                        loadCart();

                        // Show "View Orders" button if order was successful
                        if (result.status === "ORDER_SUCCESS") {
                            showViewOrdersButton(result.order_id);
                        }

                        goBackToProducts();
                    } else if (response.status === 401) {
                        logout();
                        showAuthModal();
                    } else {
                        const error = await response.json();
                        alert(error.detail || "Checkout failed");
                    }
                } catch (error) {
                    console.error("Error during checkout:", error);
                    alert("Error during checkout. Please try again.");
                }
            }

            // Order History Functions
            function toggleOrderHistory() {
                const modal = document.getElementById("order-history-modal");
                if (modal.classList.contains("hidden")) {
                    modal.classList.remove("hidden");
                    modal.classList.add("flex");
                    loadOrderHistory();
                } else {
                    modal.classList.add("hidden");
                    modal.classList.remove("flex");
                }
                lucide.createIcons();
            }

            async function viewOrderHistory() {
                if (!isAuthenticated()) {
                    showAuthModal();
                    return;
                }
                toggleOrderHistory();
            }

            async function loadOrderHistory() {
                const contentDiv = document.getElementById(
                    "order-history-content",
                );
                contentDiv.innerHTML =
                    '<div class="text-center py-8"><div class="inline-block animate-spin rounded-full h-8 w-8 border-b-2 border-gray-900"></div><p class="mt-2 text-gray-600">Loading orders...</p></div>';

                try {
                    const response = await fetch(`${API_URL}/orders`, {
                        headers: getAuthHeaders(),
                    });

                    if (response.ok) {
                        const data = await response.json();
                        const orders = data.orders || [];
                        displayOrders(orders);
                    } else {
                        contentDiv.innerHTML =
                            '<div class="text-center py-8 text-red-600">Error loading orders. Please try again.</div>';
                    }
                } catch (error) {
                    console.error("Error loading order history:", error);
                    contentDiv.innerHTML =
                        '<div class="text-center py-8 text-red-600">Error connecting to server. Please try again.</div>';
                }
            }

            function displayOrders(orders) {
                const contentDiv = document.getElementById(
                    "order-history-content",
                );

                if (!orders || orders.length === 0) {
                    contentDiv.innerHTML = `
            <div class="text-center py-8 flex flex-col items-center gap-2">
              <i data-lucide="package" class="w-12 h-12 text-gray-400"></i>
              <p class="text-gray-600">No orders yet</p>
              <p class="text-sm text-gray-500">Your order history will appear here</p>
            </div>
          `;
                    lucide.createIcons();
                    return;
                }

                let html = '<div class="space-y-4">';

                orders.forEach((order) => {
                    const orderDate = new Date(
                        order.created_at,
                    ).toLocaleString();
                    html += `
            <div class="border rounded-lg p-4 hover:shadow-md transition-shadow">
              <div class="flex justify-between items-start mb-3">
                <div>
                  <h3 class="font-semibold text-lg">Order #${order.id}</h3>
                  <p class="text-sm text-gray-600">${orderDate}</p>
                </div>
                <div class="text-right">
                  <p class="font-bold text-lg">$${order.total.toFixed(2)}</p>
                  <p class="text-sm text-gray-600">${order.items_count} item${
                      order.items_count !== 1 ? "s" : ""
                  }</p>
                </div>
              </div>
              <div class="border-t pt-3 mt-3">
                <details class="cursor-pointer">
                  <summary class="text-sm font-medium text-gray-700 hover:text-gray-900 flex items-center gap-2">
                    <i data-lucide="chevron-right" class="w-4 h-4 transition-transform"></i>
                    View Items (${order.items_count})
                  </summary>
                  <div class="mt-3 ml-6 space-y-2">
          `;

                    order.items.forEach((item) => {
                        html += `
              <div class="flex justify-between items-center py-2 border-b last:border-b-0">
                <div class="flex-1">
                  <p class="font-medium">${item.name}</p>
                  <p class="text-sm text-gray-600">Qty: ${
                      item.quantity
                  } × $${item.price.toFixed(2)}</p>
                </div>
                <p class="font-semibold">$${item.subtotal.toFixed(2)}</p>
              </div>
            `;
                    });

                    html += `
                  </div>
                </details>
              </div>
            </div>
          `;
                });

                html += "</div>";
                contentDiv.innerHTML = html;

                // Setup chevron rotation for details elements
                setTimeout(() => {
                    const detailsElements =
                        contentDiv.querySelectorAll("details");
                    detailsElements.forEach((details) => {
                        const chevron = details.querySelector(
                            'i[data-lucide="chevron-right"]',
                        );
                        if (chevron) {
                            details.addEventListener("toggle", () => {
                                if (details.open) {
                                    chevron.style.transform = "rotate(90deg)";
                                } else {
                                    chevron.style.transform = "rotate(0deg)";
                                }
                            });
                        }
                    });
                    lucide.createIcons();
                }, 50);
            }
