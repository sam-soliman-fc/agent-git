const { app } = require('@azure/functions');

app.http('chat', {
    methods: ['POST'],
    authLevel: 'anonymous',
    handler: async (request, context) => {
        // CORS headers
        const headers = {
            'Content-Type': 'application/json',
            'Access-Control-Allow-Origin': '*',
            'Access-Control-Allow-Methods': 'POST, OPTIONS',
            'Access-Control-Allow-Headers': 'Content-Type'
        };

        // Handle preflight
        if (request.method === 'OPTIONS') {
            return { status: 204, headers };
        }

        try {
            // Get config from environment variables (secure)
            const endpoint = process.env.AZURE_OPENAI_ENDPOINT;
            const apiKey = process.env.AZURE_OPENAI_API_KEY;
            const deployment = process.env.AZURE_OPENAI_DEPLOYMENT || 'gpt-4.1';
            const apiVersion = process.env.AZURE_OPENAI_API_VERSION || '2024-02-15-preview';

            if (!endpoint || !apiKey) {
                return {
                    status: 500,
                    headers,
                    body: JSON.stringify({ error: 'API not configured' })
                };
            }

            // Parse request body
            const body = await request.json();
            const { messages } = body;

            if (!messages || !Array.isArray(messages)) {
                return {
                    status: 400,
                    headers,
                    body: JSON.stringify({ error: 'Messages array required' })
                };
            }

            // Call Azure OpenAI
            const url = `${endpoint}/openai/deployments/${deployment}/chat/completions?api-version=${apiVersion}`;
            
            const response = await fetch(url, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'api-key': apiKey
                },
                body: JSON.stringify({
                    messages,
                    temperature: 0.7,
                    max_tokens: 1500
                })
            });

            if (!response.ok) {
                const errorData = await response.text();
                context.log('Azure OpenAI Error:', errorData);
                return {
                    status: response.status,
                    headers,
                    body: JSON.stringify({ error: 'AI service error', details: errorData })
                };
            }

            const data = await response.json();
            
            return {
                status: 200,
                headers,
                body: JSON.stringify({
                    content: data.choices[0].message.content,
                    usage: data.usage
                })
            };

        } catch (error) {
            context.log('Error:', error);
            return {
                status: 500,
                headers,
                body: JSON.stringify({ error: error.message })
            };
        }
    }
});
