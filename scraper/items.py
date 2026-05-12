import scrapy


class ProductItem(scrapy.Item):
    store = scrapy.Field()
    external_id = scrapy.Field()
    category = scrapy.Field()
    sub_category = scrapy.Field()
    name = scrapy.Field()
    brand = scrapy.Field()
    quantity = scrapy.Field()
    primary_price = scrapy.Field()
    primary_price_unit = scrapy.Field()
    before_discount_price = scrapy.Field()
    has_discount = scrapy.Field()
    secondary_price = scrapy.Field()
    secondary_price_unit = scrapy.Field()
    img_lnk = scrapy.Field()
