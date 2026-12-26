from oai_portal.utils.io_utils import fix_space

def is_positive_n(n: int|float)->bool:
    if n>0: return True
    return False

def is_negative_n(n: int|float)->bool:
    return not is_positive_n(n) if n!=0 else False

def not_positive_n(n: int|float)->bool:
    return is_negative_n(n) if n!=0 else True

def not_negative_n(n: int|float)-> bool:
    return is_positive_n(n) if n!=0 else True



ipn=is_positive_n
inn=is_negative_n
npn=not_positive_n
nnn=not_negative_n


if __name__=="__main__":
    def test(num_list:list[int|float]=[-999888612,-666,-512,-270.272,-122,-111.111111,-50,-44.12345678987,-33,-11.00000001,-4,-0.000000001,   0,   0.00000001,1,4,7.152462,10,30,32.32323232,64,1024,1024.10241024,909091234,])->None:
        ns = ["numbers"]+[str(n) for n in num_list]
        test_l = [
            (ipn(n), inn(n), npn(n), nnn(n)) for n in num_list
        ]
        for i, s in enumerate(["  "+s for s in fix_space("last", ns)]):
            i=i-1
            _l=test_l[i]
            if i==-1:print(f"|{s}| ipn  | inn  | npn  | nnn |"); continue
            print(f"|{s}| {_l[0]}| {_l[1]}| {_l[2]}| {_l[3]} |")
    test()

