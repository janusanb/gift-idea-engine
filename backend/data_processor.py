import pandas as pd
import json
import os
from pathlib import Path

def load_dataset(raw_data_path):
    raw_path = Path(raw_data_path)
    
    csv_files = list(raw_path.glob("*.csv"))
    json_files = list(raw_path.glob("*.json"))
    
    if csv_files:
        print(f"Loading CSV file: {csv_files[0]}")
        df = pd.read_csv(csv_files[0], low_memory=False)
    elif json_files:
        print(f"Loading JSON file: {json_files[0]}")
        df = pd.read_json(json_files[0])
    else:
        raise FileNotFoundError(
            f"No dataset file found in {raw_data_path}. "
            "Please download the Amazon Products Dataset from Kaggle "
            "and place it in data/raw/"
        )
    
    return df

def clean_product_data(df):
    print(f"Original dataset size: {len(df)} rows")
    print(f"Columns: {list(df.columns)}")
    
    required_fields = ['title']
    if 'title' not in df.columns:
        raise ValueError("Dataset must have a 'title' column")
    
    df_clean = df.dropna(subset=required_fields).copy()
    print(f"After removing rows with missing required fields: {len(df_clean)} rows")
    
    if 'title' in df_clean.columns:
        df_clean['title'] = df_clean['title'].astype(str)
    
    if 'productURL' in df_clean.columns:
        df_clean['url'] = df_clean['productURL']
    elif 'asin' in df_clean.columns:
        df_clean['url'] = df_clean['asin'].apply(lambda x: f"https://www.amazon.com/dp/{x}" if pd.notna(x) else None)
    else:
        df_clean['url'] = None
    
    if 'price' in df_clean.columns:
        if df_clean['price'].dtype == 'object':
            df_clean['price'] = pd.to_numeric(
                df_clean['price'].astype(str).str.replace('$', '').str.replace(',', '').str.replace('₹', '').str.replace('€', '').str.replace('£', ''),
                errors='coerce'
            )
        df_clean['price'] = df_clean['price'].fillna(0)
    else:
        df_clean['price'] = 0
    
    df_clean['currency'] = 'USD'
    
    if 'categoryName' in df_clean.columns:
        df_clean['category'] = df_clean['categoryName'].fillna('Uncategorized')
    else:
        df_clean['category'] = 'Uncategorized'
    
    if 'stars' in df_clean.columns:
        df_clean['average_rating'] = pd.to_numeric(df_clean['stars'], errors='coerce').fillna(0)
    else:
        df_clean['average_rating'] = 0
    
    if 'reviews' in df_clean.columns:
        df_clean['reviews_count'] = pd.to_numeric(df_clean['reviews'], errors='coerce').fillna(0).astype(int)
    else:
        df_clean['reviews_count'] = 0
    
    if 'imgUrl' in df_clean.columns:
        df_clean['image_url'] = df_clean['imgUrl'].fillna('')
    else:
        df_clean['image_url'] = ''
    
    df_clean['description'] = df_clean.apply(
        lambda row: f"{row.get('title', '')} - {row.get('category', '')}",
        axis=1
    )
    
    if 'asin' in df_clean.columns:
        df_clean['asin'] = df_clean['asin'].fillna('')
    
    standard_columns = {
        'title': 'title',
        'description': 'description',
        'url': 'url',
        'price': 'price',
        'currency': 'currency',
        'category': 'category',
        'average_rating': 'average_rating',
        'reviews_count': 'reviews_count',
        'image_url': 'image_url',
    }
    
    if 'asin' in df_clean.columns:
        standard_columns['asin'] = 'asin'
    
    final_df = pd.DataFrame()
    for std_col, src_col in standard_columns.items():
        if src_col in df_clean.columns:
            final_df[std_col] = df_clean[src_col]
        else:
            final_df[std_col] = None
    
    products = final_df.to_dict('records')
    
    print(f"Final cleaned dataset: {len(products)} products")
    return products

def save_processed_data(products, output_path):
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    
    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(products, f, indent=2, ensure_ascii=False)
    
    print(f"Saved {len(products)} processed products to {output_path}")

def main():
    raw_data_dir = Path(__file__).parent.parent / "data" / "raw"
    processed_data_path = Path(__file__).parent.parent / "data" / "processed" / "products.json"
    
    try:
        df = load_dataset(raw_data_dir)
        products = clean_product_data(df)
        save_processed_data(products, processed_data_path)
        
        print("\nData processing complete!")
        print(f"Processed products saved to: {processed_data_path}")
        
    except FileNotFoundError as e:
        print(f"\nError: {e}")
        print("\nTo download the dataset:")
        print("1. Visit https://www.kaggle.com/datasets/joyshil0599/a-comprehensive-dataset-of-100k-amazon-products")
        print("2. Download the dataset")
        print("3. Extract and place the CSV/JSON file in data/raw/")
        return 1
    except Exception as e:
        print(f"\nError processing data: {e}")
        import traceback
        traceback.print_exc()
        return 1
    
    return 0

if __name__ == "__main__":
    exit(main())
