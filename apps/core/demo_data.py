"""Curated Vietnamese demo menus. Prices and ingredients are illustrative, not medical data."""
from django.utils.text import slugify


def slug(text):
    """URL slug that keeps Vietnamese đ readable (đ -> d)."""
    return slugify(text.replace('đ', 'd').replace('Đ', 'D'))


CATEGORIES = [
    ('Cơm', 'com', '🍚'), ('Phở', 'pho', '🍜'), ('Bún', 'bun', '🥢'), ('Mì', 'mi', '🍝'),
    ('Lẩu', 'lau', '🥘'), ('Nướng', 'nuong', '🍖'), ('Ăn sáng', 'an-sang', '🥐'),
    ('Ăn vặt', 'an-vat', '🍟'), ('Đồ uống', 'do-uong', '🥤'), ('Tráng miệng', 'trang-mieng', '🍰'),
    ('Đồ chay', 'do-chay', '🥬'), ('Healthy', 'healthy', '🥗'), ('Hải sản', 'hai-san', '🦐'),
    ('Món Việt', 'mon-viet', '🇻🇳'), ('Món Hàn', 'mon-han', '🍱'), ('Món Nhật', 'mon-nhat', '🍣'),
    ('Món Âu', 'mon-au', '🍕'), ('Combo gia đình', 'combo-gia-dinh', '🏡'),
]
RESTAURANTS = [
    ('Cơm Nhà Việt', 'Cầu Giấy', 'Cơm'), ('Bếp Mẹ Nấu', 'Yên Hòa', 'Món Việt'),
    ('Phở Hà Nội 24H', 'Cầu Giấy', 'Phở'), ('Bún Bò Cố Đô', 'Dịch Vọng', 'Bún'),
    ('Gà Rán Giòn Tan', 'Cầu Giấy', 'Ăn vặt'), ('Sushi House', 'Yên Hòa', 'Món Nhật'),
    ('Seoul Kitchen', 'Dịch Vọng', 'Món Hàn'), ('Healthy Green', 'Cầu Giấy', 'Healthy'),
    ('Hải Sản Biển Xanh', 'Nghĩa Đô', 'Hải sản'), ('Lẩu Ngon 99', 'Yên Hòa', 'Lẩu'),
    ('Bánh Mì Phố Cổ', 'Cầu Giấy', 'Ăn sáng'), ('Pizza Corner', 'Láng', 'Món Âu'),
    ('Mì Cay 7 Cấp Độ', 'Dịch Vọng', 'Mì'), ('Bếp Chay An Nhiên', 'Cầu Giấy', 'Đồ chay'),
    ('Nướng Than Hồng', 'Yên Hòa', 'Nướng'),
]
MENUS = [
    [('Cơm gà áp chảo', 59000, 'chicken', 'gà, gạo, rau, nước tương'), ('Cơm bò lúc lắc', 75000, 'rice', 'bò, gạo, ớt chuông, nước tương'), ('Cơm cá kho tộ', 55000, 'rice', 'cá, gạo, nước mắm'), ('Cơm thịt kho trứng', 49000, 'rice', 'thịt heo, trứng, gạo'), ('Cơm sườn rim mật ong', 65000, 'bbq', 'heo, mật ong, gạo'), ('Cơm tôm sốt bơ tỏi', 79000, 'seafood', 'tôm, bơ, tỏi, gạo'), ('Cơm chiên Dương Châu', 45000, 'rice', 'gạo, trứng, tôm, đậu'), ('Cơm gà xé nấm hương', 55000, 'chicken', 'gà, nấm, gạo'), ('Cơm đậu hũ sốt nấm', 39000, 'vegan', 'đậu nành, nấm, gạo')],
    [('Canh cua rau đay', 55000, 'soup', 'cua, rau đay, mướp'), ('Cá trắm kho riềng', 79000, 'seafood', 'cá, riềng, nước mắm'), ('Gỏi gà bắp cải', 59000, 'salad', 'gà, bắp cải, nước mắm'), ('Rau luộc kho quẹt', 39000, 'vegan', 'rau, nước mắm, heo'), ('Thịt ba chỉ rang cháy cạnh', 69000, 'bbq', 'heo, hành, nước mắm'), ('Canh bí đỏ thịt bằm', 39000, 'soup', 'bí đỏ, heo'), ('Đậu hũ nhồi thịt', 45000, 'vegan', 'đậu nành, heo, cà chua'), ('Chả giò tôm thịt', 49000, 'bread', 'tôm, heo, bánh tráng'), ('Gà kho gừng', 65000, 'chicken', 'gà, gừng, nước mắm')],
    [('Phở bò tái', 55000, 'pho', 'bò, bánh phở, hành'), ('Phở bò chín', 55000, 'pho', 'bò, bánh phở, hành'), ('Phở gà ta', 49000, 'pho', 'gà, bánh phở, gừng'), ('Phở bò tái nạm', 65000, 'pho', 'bò, bánh phở, hành'), ('Phở bò gân', 65000, 'pho', 'bò, bánh phở, hành'), ('Phở đặc biệt', 79000, 'pho', 'bò, bánh phở, gừng'), ('Phở cuốn thịt bò', 59000, 'pho', 'bò, bánh phở, rau'), ('Phở xào bò', 65000, 'noodles', 'bò, bánh phở, cần tây'), ('Phở trộn gà', 59000, 'noodles', 'gà, bánh phở, đậu phộng')],
    [('Bún bò Huế', 59000, 'noodles', 'bò, heo, bún, sả, mắm ruốc'), ('Bún bò giò heo', 65000, 'noodles', 'bò, heo, bún'), ('Bún thịt nướng', 49000, 'noodles', 'heo, bún, đậu phộng, rau'), ('Bún chả Hà Nội', 55000, 'noodles', 'heo, bún, nước mắm'), ('Bún riêu cua', 49000, 'soup', 'cua, bún, cà chua'), ('Bún thang Hà Nội', 59000, 'soup', 'gà, trứng, giò lụa, bún'), ('Bún nem nướng', 55000, 'noodles', 'heo, bún, rau'), ('Bún cá rô đồng', 49000, 'soup', 'cá, bún, thì là'), ('Bún bò xào sả', 59000, 'noodles', 'bò, bún, sả, đậu phộng')],
    [('Gà rán giòn nguyên vị', 49000, 'chicken', 'gà, bột mì, trứng'), ('Gà rán sốt cay', 55000, 'chicken', 'gà, bột mì, ớt'), ('Cánh gà sốt phô mai', 65000, 'chicken', 'gà, sữa, bột mì'), ('Burger bò phô mai', 69000, 'burger', 'bò, bột mì, sữa'), ('Burger gà giòn', 55000, 'burger', 'gà, bột mì, trứng'), ('Khoai tây chiên', 29000, 'bread', 'khoai tây, dầu'), ('Gà viên popcorn', 39000, 'chicken', 'gà, bột mì'), ('Gà nướng BBQ', 89000, 'chicken', 'gà, mật ong'), ('Combo gà rán gia đình', 189000, 'chicken', 'gà, bột mì, khoai tây')],
    [('Sushi cá hồi', 99000, 'sushi', 'cá hồi, gạo, rong biển'), ('Sushi cá ngừ', 99000, 'sushi', 'cá ngừ, gạo, rong biển'), ('Maki bơ dưa leo', 69000, 'sushi', 'bơ, dưa leo, gạo, rong biển'), ('California roll', 119000, 'sushi', 'cua, bơ, gạo'), ('Sashimi cá hồi', 159000, 'sushi', 'cá hồi'), ('Cơm lươn Nhật', 149000, 'sushi', 'lươn, gạo, nước tương'), ('Cơm gà teriyaki', 89000, 'chicken', 'gà, gạo, nước tương'), ('Mì udon bò', 99000, 'noodles', 'bò, bột mì, nước tương'), ('Súp miso rong biển', 29000, 'soup', 'đậu nành, rong biển')],
    [('Cơm trộn bibimbap', 79000, 'korean', 'gạo, bò, trứng, rau'), ('Kimbap truyền thống', 49000, 'sushi', 'gạo, rong biển, trứng'), ('Tteokbokki phô mai', 65000, 'korean', 'gạo, sữa, ớt'), ('Gà sốt cay Hàn Quốc', 99000, 'chicken', 'gà, bột mì, ớt'), ('Canh kimchi đậu hũ', 69000, 'soup', 'cải thảo, đậu nành, ớt'), ('Miến trộn japchae', 75000, 'noodles', 'miến, bò, rau'), ('Thịt heo nướng bulgogi', 109000, 'bbq', 'heo, nước tương'), ('Bánh xèo kimchi', 69000, 'korean', 'bột mì, kimchi, trứng'), ('Cơm cuộn cá ngừ', 59000, 'sushi', 'gạo, cá ngừ, rong biển')],
    [('Salad ức gà nướng', 69000, 'salad', 'gà, xà lách, cà chua'), ('Salad cá hồi bơ', 99000, 'salad', 'cá hồi, bơ, xà lách'), ('Salad quinoa rau củ', 79000, 'salad', 'quinoa, rau, dầu ô liu'), ('Bowl gạo lứt ức gà', 75000, 'rice', 'gạo lứt, gà, rau'), ('Bowl đậu hũ nấm', 59000, 'vegan', 'đậu nành, nấm, gạo lứt'), ('Salad trái cây yogurt', 55000, 'dessert', 'trái cây, sữa'), ('Nước ép cam cà rốt', 35000, 'drink', 'cam, cà rốt'), ('Sinh tố bơ không đường', 45000, 'drink', 'bơ, sữa'), ('Súp bí đỏ kem dừa', 49000, 'soup', 'bí đỏ, dừa')],
    [('Tôm nướng bơ tỏi', 159000, 'seafood', 'tôm, bơ, tỏi'), ('Mực nướng sa tế', 139000, 'seafood', 'mực, ớt, tỏi'), ('Cá hồi áp chảo', 189000, 'seafood', 'cá hồi, bơ'), ('Nghêu hấp sả', 79000, 'seafood', 'nghêu, sả'), ('Hàu nướng phô mai', 129000, 'seafood', 'hàu, sữa'), ('Cua rang me', 259000, 'seafood', 'cua, me'), ('Cơm chiên hải sản', 79000, 'rice', 'gạo, tôm, mực, trứng'), ('Cháo hàu', 65000, 'soup', 'hàu, gạo'), ('Gỏi xoài khô mực', 89000, 'salad', 'mực, xoài, đậu phộng')],
    [('Lẩu Thái hải sản', 299000, 'soup', 'tôm, mực, cá, sả'), ('Lẩu bò nấm', 259000, 'soup', 'bò, nấm'), ('Lẩu gà lá chanh', 249000, 'soup', 'gà, lá chanh, nấm'), ('Lẩu cá lăng', 259000, 'soup', 'cá, cà chua, rau'), ('Lẩu riêu cua bắp bò', 299000, 'soup', 'cua, bò'), ('Lẩu nấm chay', 199000, 'soup', 'nấm, rau, đậu nành'), ('Lẩu kimchi thịt heo', 259000, 'soup', 'heo, kimchi'), ('Lẩu tôm chua cay', 289000, 'soup', 'tôm, ớt'), ('Lẩu cá hồi măng chua', 319000, 'soup', 'cá hồi, măng')],
    [('Bánh mì thịt nướng', 29000, 'bread', 'bột mì, heo, rau'), ('Bánh mì gà xé', 29000, 'bread', 'bột mì, gà'), ('Bánh mì trứng ốp la', 25000, 'bread', 'bột mì, trứng'), ('Bánh mì chả lụa', 27000, 'bread', 'bột mì, heo'), ('Bánh mì xíu mại', 29000, 'bread', 'bột mì, heo, cà chua'), ('Bánh mì pate đặc biệt', 35000, 'bread', 'bột mì, heo'), ('Bánh mì bò sốt tiêu', 39000, 'bread', 'bột mì, bò, tiêu'), ('Cà phê trứng', 35000, 'coffee', 'cà phê, trứng, sữa'), ('Trà đào cam sả', 35000, 'drink', 'đào, cam, sả')],
    [('Pizza Margherita', 119000, 'pizza', 'bột mì, sữa, cà chua'), ('Pizza hải sản', 159000, 'pizza', 'bột mì, tôm, mực, sữa'), ('Pizza bò BBQ', 149000, 'pizza', 'bột mì, bò, sữa'), ('Pizza nấm rau củ', 129000, 'pizza', 'bột mì, nấm, sữa'), ('Mì Ý sốt bò bằm', 89000, 'pasta', 'bột mì, bò, cà chua'), ('Mì Ý kem nấm', 79000, 'pasta', 'bột mì, sữa, nấm'), ('Mì Ý hải sản', 109000, 'pasta', 'bột mì, tôm, mực'), ('Bánh cheesecake', 49000, 'cake', 'sữa, trứng, bột mì'), ('Bánh tiramisu', 55000, 'cake', 'cà phê, sữa, trứng')],
    [('Mì cay bò cấp độ 1', 59000, 'noodles', 'bột mì, bò, ớt'), ('Mì cay hải sản', 69000, 'noodles', 'bột mì, tôm, mực, ớt'), ('Mì cay gà', 55000, 'noodles', 'bột mì, gà, ớt'), ('Mì cay nấm chay', 49000, 'noodles', 'bột mì, nấm, ớt'), ('Mì trộn xá xíu', 59000, 'noodles', 'bột mì, heo'), ('Mì xào hải sản', 69000, 'noodles', 'bột mì, tôm, mực'), ('Mì xào bò rau cải', 65000, 'noodles', 'bột mì, bò, rau'), ('Mì trứng hoành thánh', 59000, 'noodles', 'bột mì, trứng, heo'), ('Trà sữa ô long', 35000, 'drink', 'trà, sữa')],
    [('Cơm chay thập cẩm', 45000, 'vegan', 'gạo, đậu nành, rau, nấm'), ('Bún chay rau củ', 39000, 'noodles', 'bún, rau, nấm'), ('Đậu hũ sốt cà chua', 39000, 'vegan', 'đậu nành, cà chua'), ('Nấm kho tiêu', 45000, 'vegan', 'nấm, tiêu, nước tương'), ('Gỏi cuốn chay', 35000, 'salad', 'bánh tráng, rau, đậu nành'), ('Canh rong biển đậu hũ', 39000, 'soup', 'rong biển, đậu nành'), ('Cơm chiên rau củ', 45000, 'rice', 'gạo, rau, dầu'), ('Salad bơ hạt điều', 59000, 'salad', 'bơ, rau, hạt điều'), ('Chè đậu xanh nước dừa', 25000, 'dessert', 'đậu xanh, dừa, đường')],
    [('Chả cá Lã Vọng', 129000, 'seafood', 'cá, thì là, bún, đậu phộng'), ('Cơm sườn nướng than hoa', 55000, 'bbq', 'gạo, heo, nước mắm'), ('Nem lụi nướng sả', 59000, 'bbq', 'heo, sả, bánh tráng'), ('Nem chua nướng', 45000, 'bbq', 'heo, thính, tỏi'), ('Sườn nướng mật ong', 79000, 'bbq', 'heo, mật ong'), ('Gà nướng muối ớt', 99000, 'chicken', 'gà, ớt, muối'), ('Ba chỉ nướng sả', 79000, 'bbq', 'heo, sả'), ('Bò nướng lá lốt', 89000, 'bbq', 'bò, lá lốt'), ('Bánh flan caramel', 25000, 'dessert', 'sữa, trứng, đường')],
]
CHEF_NAMES = ['Nguyễn Minh Tuấn', 'Lê Hoàng Anh', 'Trần Thảo Vy', 'Phạm Quốc Bảo', 'Võ Ngọc Lan',
    'Đặng Thành Nam', 'Nguyễn Mai Hương', 'Trần Hữu Phúc', 'Lê Thanh Hà', 'Phan Minh Khang',
    'Vũ Thị Thu', 'Bùi Anh Khoa', 'Đỗ Hồng Nhung', 'Huỳnh Gia Huy', 'Ngô Bảo Trâm']
# Older demo databases used Saigon-style names; manage.py hanoi_refresh renames them in place (old -> new).
RENAMED = {
    'Bánh Mì Sài Gòn': 'Bánh Mì Phố Cổ', 'Cơm Tấm Sườn Nướng': 'Nướng Than Hồng',
    'Canh chua cá lóc': 'Canh cua rau đay', 'Cá bớp kho tiêu': 'Cá trắm kho riềng', 'Bún mắm miền Tây': 'Bún thang Hà Nội',
    'Lẩu gà lá é': 'Lẩu gà lá chanh', 'Lẩu cá kèo': 'Lẩu cá lăng', 'Cà phê sữa đá': 'Cà phê trứng',
    'Cơm tấm sườn bì chả': 'Chả cá Lã Vọng', 'Cơm tấm sườn nướng': 'Cơm sườn nướng than hoa',
    'Cơm tấm sườn trứng': 'Nem lụi nướng sả', 'Cơm tấm chả trứng': 'Nem chua nướng',
}
