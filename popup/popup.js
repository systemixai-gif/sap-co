// ARIA Chrome Extension - Popup JavaScript

class AriaPopup {
    constructor() {
        this.isListening = false;
        this.recognition = null;
        this.currentTask = null;
        this.init();
    }

    init() {
        this.setupEventListeners();
        this.setupSpeechRecognition();
        this.loadUserData();
        this.updateIntegrationStatus();
    }

    setupEventListeners() {
        // Voice command button
        document.getElementById('voiceBtn').addEventListener('click', () => {
            this.startVoiceCommand();
        });

        // Quick action buttons
        document.getElementById('emailBtn').addEventListener('click', () => {
            this.executeAction('email');
        });

        document.getElementById('reportBtn').addEventListener('click', () => {
            this.executeAction('report');
        });

        document.getElementById('scheduleBtn').addEventListener('click', () => {
            this.executeAction('schedule');
        });

        document.getElementById('taskBtn').addEventListener('click', () => {
            this.executeAction('task');
        });

        // AI suggestions
        document.querySelectorAll('.suggestion-item').forEach(item => {
            item.addEventListener('click', () => {
                const action = item.dataset.action;
                this.executeSuggestion(action);
            });
        });

        // Voice modal controls
        document.getElementById('voiceStop').addEventListener('click', () => {
            this.stopVoiceCommand();
        });

        document.getElementById('taskClose').addEventListener('click', () => {
            this.closeCurrentTask();
        });

        // Settings button
        document.getElementById('settingsBtn').addEventListener('click', () => {
            this.openSettings();
        });

        // Integration items
        document.querySelectorAll('.integration-item').forEach(item => {
            item.addEventListener('click', () => {
                const platform = item.dataset.platform;
                this.toggleIntegration(platform);
            });
        });
    }

    setupSpeechRecognition() {
        if ('webkitSpeechRecognition' in window || 'SpeechRecognition' in window) {
            const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
            this.recognition = new SpeechRecognition();
            this.recognition.continuous = false;
            this.recognition.interimResults = true;
            this.recognition.lang = 'en-US';

            this.recognition.onstart = () => {
                this.isListening = true;
                document.getElementById('voiceModal').style.display = 'flex';
            };

            this.recognition.onresult = (event) => {
                let transcript = '';
                for (let i = event.resultIndex; i < event.results.length; i++) {
                    transcript += event.results[i][0].transcript;
                }
                document.getElementById('voiceTranscript').textContent = transcript;
            };

            this.recognition.onend = () => {
                this.isListening = false;
                const transcript = document.getElementById('voiceTranscript').textContent;
                if (transcript.trim()) {
                    this.processVoiceCommand(transcript);
                }
                document.getElementById('voiceModal').style.display = 'none';
            };

            this.recognition.onerror = (event) => {
                console.error('Speech recognition error:', event.error);
                this.isListening = false;
                document.getElementById('voiceModal').style.display = 'none';
                this.showNotification('Voice recognition error. Please try again.', 'error');
            };
        }
    }

    startVoiceCommand() {
        if (this.recognition && !this.isListening) {
            document.getElementById('voiceTranscript').textContent = '';
            this.recognition.start();
        } else {
            this.showNotification('Voice recognition not supported in this browser.', 'warning');
        }
    }

    stopVoiceCommand() {
        if (this.recognition && this.isListening) {
            this.recognition.stop();
        }
    }

    processVoiceCommand(transcript) {
        this.showCurrentTask('Processing voice command...', transcript);
        
        // Simulate AI processing
        setTimeout(() => {
            const action = this.parseVoiceCommand(transcript);
            this.executeVoiceAction(action, transcript);
        }, 1500);
    }

    parseVoiceCommand(transcript) {
        const lower = transcript.toLowerCase();
        
        if (lower.includes('email') || lower.includes('send') || lower.includes('follow up')) {
            return 'email';
        } else if (lower.includes('report') || lower.includes('generate') || lower.includes('analytics')) {
            return 'report';
        } else if (lower.includes('schedule') || lower.includes('meeting') || lower.includes('calendar')) {
            return 'schedule';
        } else if (lower.includes('task') || lower.includes('create') || lower.includes('reminder')) {
            return 'task';
        } else {
            return 'general';
        }
    }

    executeVoiceAction(action, transcript) {
        const actions = {
            email: () => this.createEmail(transcript),
            report: () => this.generateReport(transcript),
            schedule: () => this.scheduleEvent(transcript),
            task: () => this.createTask(transcript),
            general: () => this.processGeneralCommand(transcript)
        };

        if (actions[action]) {
            actions[action]();
        } else {
            this.showNotification('Command not recognized. Please try again.', 'warning');
            this.closeCurrentTask();
        }
    }

    executeAction(type) {
        const actions = {
            email: 'Creating automated email...',
            report: 'Generating business report...',
            schedule: 'Scheduling meeting...',
            task: 'Creating new task...'
        };

        this.showCurrentTask(actions[type]);
        
        // Simulate processing
        setTimeout(() => {
            this.completeAction(type);
        }, 2000);
    }

    executeSuggestion(action) {
        const suggestions = {
            'email-followup': 'Creating follow-up email for recent leads...',
            'weekly-report': 'Generating weekly sales report...',
            'team-meeting': 'Scheduling team meeting...'
        };

        this.showCurrentTask(suggestions[action] || 'Processing suggestion...');
        
        setTimeout(() => {
            this.completeSuggestion(action);
        }, 2500);
    }

    showCurrentTask(title, subtitle = '') {
        const taskElement = document.getElementById('currentTask');
        const titleElement = taskElement.querySelector('.task-title');
        const progressElement = document.getElementById('progressFill');
        const progressText = document.getElementById('progressText');

        titleElement.textContent = title;
        progressText.textContent = subtitle || 'Processing...';
        taskElement.style.display = 'block';

        // Animate progress
        let progress = 0;
        const interval = setInterval(() => {
            progress += Math.random() * 15;
            if (progress > 100) progress = 100;
            progressElement.style.width = progress + '%';
            
            if (progress >= 100) {
                clearInterval(interval);
            }
        }, 200);

        this.currentTask = { interval, element: taskElement };
    }

    closeCurrentTask() {
        if (this.currentTask) {
            clearInterval(this.currentTask.interval);
            this.currentTask.element.style.display = 'none';
            this.currentTask = null;
        }
    }

    completeAction(type) {
        const completionMessages = {
            email: 'Email draft created and ready to send!',
            report: 'Report generated successfully!',
            schedule: 'Meeting scheduled and invites sent!',
            task: 'Task created and added to your workflow!'
        };

        this.showNotification(completionMessages[type], 'success');
        this.closeCurrentTask();
        this.updateStats();
    }

    completeSuggestion(action) {
        const completionMessages = {
            'email-followup': 'Follow-up emails created for 5 leads!',
            'weekly-report': 'Weekly sales report generated and shared!',
            'team-meeting': 'Team meeting scheduled for tomorrow at 2 PM!'
        };

        this.showNotification(completionMessages[action] || 'Task completed!', 'success');
        this.closeCurrentTask();
        this.updateStats();
    }

    createEmail(transcript) {
        this.updateTaskProgress('Analyzing email context...', 30);
        setTimeout(() => {
            this.updateTaskProgress('Generating email content...', 70);
            setTimeout(() => {
                this.updateTaskProgress('Email ready for review!', 100);
                setTimeout(() => {
                    this.showNotification('Email draft created based on your voice command!', 'success');
                    this.closeCurrentTask();
                    this.updateStats();
                }, 1000);
            }, 1000);
        }, 1000);
    }

    generateReport(transcript) {
        this.updateTaskProgress('Collecting data from integrations...', 25);
        setTimeout(() => {
            this.updateTaskProgress('Analyzing performance metrics...', 60);
            setTimeout(() => {
                this.updateTaskProgress('Formatting report...', 90);
                setTimeout(() => {
                    this.showNotification('Business report generated and ready for download!', 'success');
                    this.closeCurrentTask();
                    this.updateStats();
                }, 1000);
            }, 1500);
        }, 1000);
    }

    scheduleEvent(transcript) {
        this.updateTaskProgress('Checking calendar availability...', 40);
        setTimeout(() => {
            this.updateTaskProgress('Finding optimal time slots...', 80);
            setTimeout(() => {
                this.showNotification('Meeting scheduled and calendar invites sent!', 'success');
                this.closeCurrentTask();
                this.updateStats();
            }, 1500);
        }, 1000);
    }

    createTask(transcript) {
        this.updateTaskProgress('Creating task from voice input...', 60);
        setTimeout(() => {
            this.updateTaskProgress('Adding to workflow...', 90);
            setTimeout(() => {
                this.showNotification('Task created and added to your workflow!', 'success');
                this.closeCurrentTask();
                this.updateStats();
            }, 1000);
        }, 1000);
    }

    processGeneralCommand(transcript) {
        this.updateTaskProgress('Understanding your request...', 50);
        setTimeout(() => {
            this.showNotification('Command processed! Check your connected apps for updates.', 'info');
            this.closeCurrentTask();
        }, 2000);
    }

    updateTaskProgress(text, progress) {
        if (this.currentTask) {
            document.getElementById('progressText').textContent = text;
            document.getElementById('progressFill').style.width = progress + '%';
        }
    }

    showNotification(message, type = 'info') {
        // Create notification element
        const notification = document.createElement('div');
        notification.className = `notification notification-${type}`;
        notification.textContent = message;
        notification.style.cssText = `
            position: fixed;
            top: 20px;
            right: 20px;
            background: ${type === 'success' ? '#27ae60' : type === 'error' ? '#e74c3c' : type === 'warning' ? '#f39c12' : '#4A90E2'};
            color: white;
            padding: 12px 20px;
            border-radius: 8px;
            font-size: 14px;
            font-weight: 500;
            box-shadow: 0 4px 12px rgba(0, 0, 0, 0.15);
            z-index: 10000;
            animation: slideInRight 0.3s ease;
            max-width: 300px;
        `;

        document.body.appendChild(notification);

        // Auto remove after 3 seconds
        setTimeout(() => {
            notification.style.animation = 'slideOutRight 0.3s ease';
            setTimeout(() => {
                if (notification.parentNode) {
                    notification.parentNode.removeChild(notification);
                }
            }, 300);
        }, 3000);

        // Also send Chrome notification
        if (chrome && chrome.notifications) {
            chrome.notifications.create({
                type: 'basic',
                iconUrl: '../icons/icon-48.png',
                title: 'ARIA Assistant',
                message: message
            });
        }
    }

    updateStats() {
        // Simulate updating stats
        const taskCount = document.querySelector('.stat-value');
        const timeCount = document.querySelectorAll('.stat-value')[1];
        
        if (taskCount) {
            const current = parseInt(taskCount.textContent);
            taskCount.textContent = current + 1;
        }
        
        if (timeCount) {
            const current = parseFloat(timeCount.textContent);
            timeCount.textContent = (current + 0.1).toFixed(1) + 'h';
        }

        // Save to storage
        chrome.storage.local.set({
            tasksToday: parseInt(taskCount?.textContent || 0),
            timeSaved: parseFloat(timeCount?.textContent || 0)
        });
    }

    loadUserData() {
        chrome.storage.local.get(['tasksToday', 'timeSaved'], (result) => {
            if (result.tasksToday) {
                document.querySelector('.stat-value').textContent = result.tasksToday;
            }
            if (result.timeSaved) {
                document.querySelectorAll('.stat-value')[1].textContent = result.timeSaved.toFixed(1) + 'h';
            }
        });
    }

    updateIntegrationStatus() {
        // Simulate checking integration status
        const integrations = ['salesforce', 'hubspot', 'slack', 'teams'];
        
        integrations.forEach((platform, index) => {
            setTimeout(() => {
                const element = document.querySelector(`[data-platform="${platform}"]`);
                if (element) {
                    // Randomly set some as connected for demo
                    const isConnected = Math.random() > 0.3;
                    element.className = `integration-item ${isConnected ? 'connected' : 'disconnected'}`;
                }
            }, index * 200);
        });
    }

    toggleIntegration(platform) {
        const element = document.querySelector(`[data-platform="${platform}"]`);
        const isConnected = element.classList.contains('connected');
        
        if (isConnected) {
            this.showNotification(`Disconnecting from ${platform}...`, 'warning');
            setTimeout(() => {
                element.className = 'integration-item disconnected';
                this.showNotification(`Disconnected from ${platform}`, 'info');
            }, 1000);
        } else {
            this.showNotification(`Connecting to ${platform}...`, 'info');
            setTimeout(() => {
                element.className = 'integration-item connected';
                this.showNotification(`Connected to ${platform}!`, 'success');
            }, 1500);
        }
    }

    openSettings() {
        // Open settings page or modal
        chrome.tabs.create({ url: chrome.runtime.getURL('settings/settings.html') });
    }
}

// Initialize popup when DOM is loaded
document.addEventListener('DOMContentLoaded', () => {
    new AriaPopup();
});

// Add CSS animations
const style = document.createElement('style');
style.textContent = `
    @keyframes slideInRight {
        from { transform: translateX(100%); opacity: 0; }
        to { transform: translateX(0); opacity: 1; }
    }
    
    @keyframes slideOutRight {
        from { transform: translateX(0); opacity: 1; }
        to { transform: translateX(100%); opacity: 0; }
    }
`;
document.head.appendChild(style);

