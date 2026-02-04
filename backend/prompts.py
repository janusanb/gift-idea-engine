from typing import Dict, Any

def get_intent_extraction_prompt(user_responses: Dict[str, str]) -> str:
    recipient = user_responses.get('recipient', '')
    occasion = user_responses.get('occasion', '')
    budget = user_responses.get('budget', '')
    hobbies = user_responses.get('hobbies', '')
    pain_points = user_responses.get('pain_points', '')
    vibe = user_responses.get('vibe', '')
    
    prompt = f"""You are parsing gift preferences from user responses.

User responses:
- Recipient: {recipient}
- Occasion: {occasion}
- Budget: {budget}
- Hobbies/Interests: {hobbies}
- Pain points: {pain_points}
- Desired vibe: {vibe}

Extract structured preferences as JSON. Parse the budget into min and max values.
Generate 3-5 semantic search queries that would help find relevant products.

Return ONLY valid JSON in this exact format:
{{
  "recipient_type": "...",
  "occasion": "...",
  "budget_min": 0,
  "budget_max": 0,
  "interests": ["...", "..."],
  "practical_needs": ["...", "..."],
  "gift_vibe": "...",
  "search_queries": ["...", "...", "..."]
}}

Important:
- budget_min and budget_max should be numeric values (0 if not specified)
- interests should be an array of strings extracted from hobbies
- practical_needs should be an array of strings extracted from pain_points
- search_queries should be 3-5 diverse semantic queries for product search
- Return ONLY the JSON, no additional text or markdown formatting
"""
    return prompt

def get_recommendation_generation_prompt(intent_json: Dict[str, Any], retrieved_products: list) -> str:
    products_text = ""
    for i, product in enumerate(retrieved_products[:20], 1):  # Limit to top 20
        product_id = product.get('id', product.get('url', f'product_{i}'))
        products_text += f"""
Product {i} (ID: {product_id}):
- Title: {product.get('title', 'N/A')}
- Category: {product.get('category', 'N/A')}
- Price: ${product.get('price', 0):.2f} {product.get('currency', 'USD')}
- Rating: {product.get('rating', 0)} ({product.get('reviews_count', 0)} reviews)
- URL: {product.get('url', 'N/A')}
- Image: {product.get('image_url', 'N/A')}
"""
    
    prompt = f"""You are a thoughtful gift recommendation engine.

User is looking for a gift with these preferences:
{{
  "recipient_type": "{intent_json.get('recipient_type', '')}",
  "occasion": "{intent_json.get('occasion', '')}",
  "budget_min": {intent_json.get('budget_min', 0)},
  "budget_max": {intent_json.get('budget_max', 0)},
  "interests": {intent_json.get('interests', [])},
  "practical_needs": {intent_json.get('practical_needs', [])},
  "gift_vibe": "{intent_json.get('gift_vibe', '')}"
}}

Here are relevant products from our catalog:
{products_text}

Select the top 5 most appropriate gifts. For each:
1. Explain WHY this gift matches their preferences
2. Connect it to something specific they mentioned (interests, pain points, occasion)
3. Note any caveats (size, shipping, customization needed) if relevant
4. Ensure the price fits within budget_min and budget_max (if both are > 0)

Return ONLY valid JSON in this exact format:
{{
  "recommendations": [
    {{
      "product_id": "...",
      "title": "...",
      "price": "...",
      "currency": "...",
      "image_url": "...",
      "purchase_url": "...",
      "reasoning": "...",
      "match_score": 0.0
    }}
  ]
}}

Important:
- match_score should be between 0.0 and 1.0 indicating how well it matches
- reasoning should be 2-3 sentences explaining the connection
- Only include products that fit the budget (if budget_max > 0)
- Return ONLY the JSON, no additional text or markdown formatting
- Use the exact product_id (from the Product ID field), title, price, currency, image_url, and purchase_url (use URL field) from the products above
"""
    return prompt
